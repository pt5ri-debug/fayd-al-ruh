"""Knowledge persistence: atomic, faithful, and tolerant of a corrupt record."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from core.belief import Belief, BeliefStatus
from core.entity import Entity, EntityType
from core.evidence import Evidence
from core.knowledge_graph import KnowledgeGraph
from core.knowledge_persistence import (
    LEGACY_SCHEMA_VERSION,
    META_KEY,
    NAMESPACE_BELIEFS,
    NAMESPACE_ENTITIES,
    NAMESPACE_META,
    NAMESPACE_RELATIONS,
    SCHEMA_VERSION,
    KnowledgePersistence,
    LoadReport,
    SchemaVersionError,
    SnapshotValidationError,
)
from core.relation import Relation
from storage.json_store import JsonStore
from storage.sqlite_store import SqliteStore


@pytest.fixture(params=["sqlite", "json"])
def store(request, tmp_path):
    if request.param == "sqlite":
        return SqliteStore(tmp_path / "kg.db")
    return JsonStore(tmp_path / "json")


def _graph() -> KnowledgeGraph:
    graph = KnowledgeGraph()
    graph.add_entity(Entity(EntityType.CONCEPT, "porosity", id="E-por", confidence=0.7))
    graph.add_entity(Entity(EntityType.CONCEPT, "permeability", id="E-per"))
    item = Evidence("measured", "SPE", True, 0.9, data={"source_reference": "doc-1"})
    graph.add_evidence(item)
    graph.add_relation(
        Relation(source="E-por", target="E-per", relation_type="increases", confidence=0.8, evidence_ids=[item.id])
    )
    return graph


# -- round trip -----------------------------------------------------------


def test_a_save_reports_what_it_wrote(store):
    report = KnowledgePersistence(store).save(_graph())
    assert report.entities == 2
    assert report.relations == 1
    assert report.evidence == 1
    assert "saved" in report.describe()


def test_a_round_trip_preserves_the_graph(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    loaded, report = persistence.load()
    assert report.ok is True
    assert len(loaded.entities) == 2
    assert len(loaded.relations) == 1
    assert len(loaded.evidence) == 1
    relation = next(iter(loaded.relations.values()))
    assert relation.relation_type == "increases"
    assert relation.confidence == pytest.approx(0.8)
    assert relation.evidence_ids


def test_a_round_trip_preserves_entity_identity_and_confidence(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    loaded, _ = persistence.load()
    entity = loaded.get_entity("E-por")
    assert entity is not None
    assert entity.name == "porosity"
    assert entity.confidence == pytest.approx(0.7)


def test_a_round_trip_preserves_evidence_metadata(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    loaded, _ = persistence.load()
    item = next(iter(loaded.evidence.values()))
    assert item.data["source_reference"] == "doc-1"


def test_a_round_trip_preserves_an_inactive_relation(store):
    graph = _graph()
    relation = next(iter(graph.relations.values()))
    relation.deactivate()
    persistence = KnowledgePersistence(store)
    persistence.save(graph)
    loaded, _ = persistence.load()
    assert next(iter(loaded.relations.values())).active is False


def test_versions_are_stored_and_read_back(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph(), versions={"E-por": [{"version": 1}]})
    assert persistence.versions() == {"E-por": [{"version": 1}]}


# -- empty and missing ----------------------------------------------------


def test_loading_an_empty_store_is_not_an_error(store):
    loaded, report = KnowledgePersistence(store).load()
    assert report.ok is False
    assert len(loaded.entities) == 0
    assert "no stored graph" in report.describe()


def test_exists_is_false_before_a_save_and_true_after(store):
    persistence = KnowledgePersistence(store)
    assert persistence.exists() is False
    persistence.save(_graph())
    assert persistence.exists() is True


# -- atomicity ------------------------------------------------------------


def test_the_meta_marker_is_written_last(store):
    """The meta document is the completion marker: its presence means a whole save."""
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    meta = store.load(NAMESPACE_META, META_KEY)
    assert isinstance(meta, dict)
    assert meta["entities"] == 2


def test_a_store_without_the_marker_is_not_a_graph(store):
    # Entity records present, but no completion marker -> no graph.
    store.save(NAMESPACE_ENTITIES, "orphan", {"id": "orphan"})
    loaded, report = KnowledgePersistence(store).load()
    assert report.ok is False
    assert len(loaded.entities) == 0


# -- corruption tolerance -------------------------------------------------


def test_a_corrupt_record_is_skipped_and_counted(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    store.save(NAMESPACE_ENTITIES, "broken", {"not": "an entity"})
    loaded, report = persistence.load()
    assert report.skipped == 1
    assert len(loaded.entities) == 2
    assert "skipped" in report.describe()


def test_a_relation_with_a_missing_entity_is_skipped(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    # Overwrite one entity with a broken record; the relation that pointed at it
    # cannot be re-added, so it is skipped -- the rest of the graph still loads.
    store.save(NAMESPACE_ENTITIES, "E-por", {"broken": True})
    _loaded, report = persistence.load()
    assert report.skipped >= 1
    assert report.entities == 1


def test_load_into_an_existing_graph_adds_to_it(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    target = KnowledgeGraph()
    target.add_entity(Entity(EntityType.CONCEPT, "extra", id="E-extra"))
    loaded, _ = persistence.load(target)
    assert loaded is target
    assert len(loaded.entities) == 3


# -- clear ----------------------------------------------------------------


def test_clear_removes_every_record(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    persistence.clear()
    assert persistence.exists() is False
    loaded, report = persistence.load()
    assert len(loaded.entities) == 0
    assert report.ok is False


def test_a_load_report_describes_an_empty_result():
    report = LoadReport(path="nowhere")
    assert "no stored graph" in report.describe()


class _FlakyStore:
    """A store wrapper that fails one selected write, for failure injection."""

    def __init__(self, store, *, fail_at: int):
        self.store = store
        self.fail_at = fail_at
        self.calls = 0

    def __getattr__(self, name):
        return getattr(self.store, name)

    def save(self, namespace, key, value):
        self.calls += 1
        if self.calls == self.fail_at:
            raise OSError("injected store write failure")
        return self.store.save(namespace, key, value)


def _belief_graph():
    graph = _graph()
    support = next(iter(graph.evidence.values()))
    contradict = Evidence("contradicting measurement", "Lab", supports=False, strength=0.4, id="EV-contra")
    graph.add_evidence(contradict)
    belief = Belief(
        "porosity increases permeability",
        confidence=0.7,
        status=BeliefStatus.ACCEPTED,
        source_hypothesis_id="H-porosity",
        id="B-porosity",
        supporting_evidence=[support.id],
        contradicting_evidence=[contradict.id],
        metadata={"provenance": "SPE-1", "review": "accepted"},
    )
    graph.add_belief(belief)
    relation = next(iter(graph.relations.values()))
    relation.belief_id = belief.id
    relation.evidence_ids.append(contradict.id)
    return graph, belief


def _namespace(store, kind: str) -> str:
    meta = store.load(NAMESPACE_META, META_KEY)
    return meta.get("record_namespaces", {}).get(kind, kind)


def _make_legacy(store):
    meta = store.load(NAMESPACE_META, META_KEY)
    meta["schema_version"] = LEGACY_SCHEMA_VERSION
    meta.pop("record_namespaces", None)
    meta.pop("retired_namespaces", None)
    meta.pop("beliefs", None)
    store.save(NAMESPACE_META, META_KEY, meta)


# -- F-07A: atomic save ----------------------------------------------------


def test_graph_persistence_save_failure_preserves_previous_snapshot(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())

    new = KnowledgeGraph()
    new.add_entity(Entity(EntityType.CONCEPT, "new", id="E-new"))
    failing = _FlakyStore(store, fail_at=2)
    with pytest.raises(OSError):
        KnowledgePersistence(failing).save(new)

    loaded, report = persistence.load()
    assert report.ok is True
    assert set(loaded.entities) == {"E-por", "E-per"}
    assert "E-new" not in loaded.entities


def test_graph_persistence_never_exposes_partial_snapshot(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())

    new = KnowledgeGraph()
    new.add_entity(Entity(EntityType.CONCEPT, "new", id="E-new"))
    failing = _FlakyStore(store, fail_at=2)
    with pytest.raises(OSError):
        KnowledgePersistence(failing).save(new)

    loaded, _ = persistence.load()
    assert set(loaded.entities) == {"E-por", "E-per"}
    assert loaded.validate() == []


def test_graph_persistence_serialization_failure_preserves_previous_snapshot(store, monkeypatch):
    import core.knowledge_persistence as persistence_module

    persistence = KnowledgePersistence(store)
    persistence.save(_graph())

    def boom(_entity):
        raise RuntimeError("serialization failure")

    monkeypatch.setattr(persistence_module, "_entity_to_primitive", boom)
    with pytest.raises(RuntimeError):
        persistence.save(_graph())

    loaded, _ = persistence.load()
    assert set(loaded.entities) == {"E-por", "E-per"}


def test_graph_persistence_concurrent_saves_are_serialized(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    errors = []

    def write(index):
        try:
            graph = KnowledgeGraph()
            graph.add_entity(Entity(EntityType.CONCEPT, f"n{index}", id=f"E-n{index}"))
            KnowledgePersistence(store).save(graph)
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=write, args=(index,)) for index in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    loaded, report = persistence.load()
    assert report.schema_version == SCHEMA_VERSION
    assert len(loaded.entities) == 1


def test_graph_persistence_temporary_file_cleanup(tmp_path, monkeypatch):
    store = JsonStore(tmp_path / "json")
    persistence = KnowledgePersistence(store)

    def fail_replace(_self, _target):
        raise OSError("injected replacement failure")

    with monkeypatch.context() as context:
        context.setattr(Path, "replace", fail_replace)
        with pytest.raises(OSError):
            persistence.save(_graph())

    assert not list((tmp_path / "json").rglob("*.tmp"))


def test_graph_persistence_successful_save_replaces_snapshot(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())

    replacement = KnowledgeGraph()
    replacement.add_entity(Entity(EntityType.CONCEPT, "replacement", id="E-replacement"))
    persistence.save(replacement)

    loaded, _ = persistence.load()
    assert set(loaded.entities) == {"E-replacement"}


# -- F-07B: beliefs --------------------------------------------------------


def test_graph_persistence_round_trips_beliefs(store):
    graph, belief = _belief_graph()
    persistence = KnowledgePersistence(store)
    report = persistence.save(graph)

    assert report.beliefs == 1
    loaded, load_report = persistence.load()
    restored = loaded.get_belief(belief.id)
    assert restored is not None
    assert load_report.beliefs == 1
    assert restored.statement == belief.statement
    assert restored.confidence == pytest.approx(belief.confidence)
    assert restored.status is belief.status
    assert restored.source_hypothesis_id == belief.source_hypothesis_id
    assert restored.created_at == belief.created_at
    assert restored.updated_at == belief.updated_at


def test_graph_persistence_preserves_belief_evidence_references(store):
    graph, belief = _belief_graph()
    persistence = KnowledgePersistence(store)
    persistence.save(graph)

    loaded, _ = persistence.load()
    restored = loaded.get_belief(belief.id)
    assert restored is not None
    assert restored.supporting_evidence == belief.supporting_evidence
    assert restored.contradicting_evidence == belief.contradicting_evidence
    relation = next(iter(loaded.relations.values()))
    assert relation.belief_id == belief.id
    assert relation.evidence_ids == list(belief.supporting_evidence) + list(belief.contradicting_evidence)


def test_graph_persistence_preserves_belief_metadata_and_provenance(store):
    graph, belief = _belief_graph()
    persistence = KnowledgePersistence(store)
    persistence.save(graph)

    loaded, _ = persistence.load()
    restored = loaded.get_belief(belief.id)
    assert restored is not None
    assert restored.metadata == {"provenance": "SPE-1", "review": "accepted"}
    assert restored.source_hypothesis_id == "H-porosity"


def test_graph_persistence_rejects_malformed_belief_record(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    namespace = _namespace(store, NAMESPACE_BELIEFS)
    store.save(namespace, "B-bad", {"id": "B-bad"})

    target = KnowledgeGraph()
    target.add_entity(Entity(EntityType.CONCEPT, "keep", id="E-keep"))
    with pytest.raises(SnapshotValidationError):
        persistence.load(target)
    assert set(target.entities) == {"E-keep"}


def test_graph_persistence_round_trip_preserves_existing_graph_records(store):
    graph = _graph()
    persistence = KnowledgePersistence(store)
    persistence.save(graph)
    loaded, _ = persistence.load()

    assert set(loaded.entities) == set(graph.entities)
    assert set(loaded.evidence) == set(graph.evidence)
    assert set(loaded.relations) == set(graph.relations)
    loaded_entity = loaded.get_entity("E-por")
    original_entity = graph.get_entity("E-por")
    assert loaded_entity is not None
    assert original_entity is not None
    assert loaded_entity.properties == original_entity.properties
    original = next(iter(graph.relations.values()))
    restored = loaded.get_relation(original.id)
    assert restored is not None
    assert restored.relation_type == original.relation_type
    assert restored.confidence == pytest.approx(original.confidence)
    assert restored.evidence_ids == original.evidence_ids


# -- F-07C: schema compatibility ------------------------------------------


def test_graph_persistence_refuses_newer_major_schema(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    meta = store.load(NAMESPACE_META, META_KEY)
    meta["schema_version"] = SCHEMA_VERSION + 1
    store.save(NAMESPACE_META, META_KEY, meta)

    with pytest.raises(SchemaVersionError):
        persistence.load()


def test_graph_persistence_accepts_supported_current_schema(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    meta = store.load(NAMESPACE_META, META_KEY)

    assert meta["schema_version"] == SCHEMA_VERSION
    loaded, report = persistence.load()
    assert report.schema_version == SCHEMA_VERSION
    assert len(loaded.entities) == 2


def test_graph_persistence_imports_supported_legacy_snapshot(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    _make_legacy(store)

    loaded, report = persistence.load_legacy()
    assert report.schema_version == LEGACY_SCHEMA_VERSION
    assert set(loaded.entities) == {"E-por", "E-per"}
    assert len(loaded.relations) == 1


def test_graph_persistence_legacy_import_does_not_modify_source(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    _make_legacy(store)
    before_meta = store.load(NAMESPACE_META, META_KEY)
    before_entities = {
        key: store.load(NAMESPACE_ENTITIES, key)
        for key in store.list_keys(NAMESPACE_ENTITIES)
    }

    persistence.import_legacy()

    assert store.load(NAMESPACE_META, META_KEY) == before_meta
    assert {
        key: store.load(NAMESPACE_ENTITIES, key)
        for key in store.list_keys(NAMESPACE_ENTITIES)
    } == before_entities


def test_graph_persistence_rejects_malformed_schema(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    meta = store.load(NAMESPACE_META, META_KEY)
    meta["schema_version"] = "two"
    store.save(NAMESPACE_META, META_KEY, meta)

    with pytest.raises(SchemaVersionError):
        persistence.load()


def test_newer_schema_rejection_preserves_existing_graph(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    meta = store.load(NAMESPACE_META, META_KEY)
    meta["schema_version"] = SCHEMA_VERSION + 1
    store.save(NAMESPACE_META, META_KEY, meta)

    target = KnowledgeGraph()
    target.add_entity(Entity(EntityType.CONCEPT, "keep", id="E-keep"))
    with pytest.raises(SchemaVersionError):
        persistence.load(target)
    assert set(target.entities) == {"E-keep"}


# -- safe restore ----------------------------------------------------------


def _store_broken_relation(store):
    namespace = _namespace(store, NAMESPACE_RELATIONS)
    store.save(
        namespace,
        "R-missing",
        {
            "id": "R-missing",
            "source": "E-missing",
            "target": "E-por",
            "relation_type": "increases",
            "confidence": 0.5,
            "belief_id": None,
            "evidence_ids": [],
            "metadata": {},
            "active": True,
        },
    )


def test_graph_persistence_load_failure_preserves_destination_graph(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    _store_broken_relation(store)

    target = KnowledgeGraph()
    target.add_entity(Entity(EntityType.CONCEPT, "keep", id="E-keep"))
    with pytest.raises(SnapshotValidationError):
        persistence.load(target)
    assert set(target.entities) == {"E-keep"}


def test_graph_persistence_rejects_broken_references_without_partial_load(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    _store_broken_relation(store)

    with pytest.raises(SnapshotValidationError):
        persistence.load()


def test_graph_persistence_validation_precedes_graph_mutation(store):
    persistence = KnowledgePersistence(store)
    persistence.save(_graph())
    _store_broken_relation(store)

    target = KnowledgeGraph()
    target.add_entity(Entity(EntityType.CONCEPT, "keep", id="E-keep"))
    with pytest.raises(SnapshotValidationError):
        persistence.load(target)
    assert target.get_entity("E-keep") is not None
    assert "E-por" not in target.entities
