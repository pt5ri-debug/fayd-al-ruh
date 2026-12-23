"""Phase 3-M.14: graph-aware retrieval and ontology annotation accuracy.

The two findings this phase resolves are deliberately small:

* ``MemoryRetriever.by_entity`` accepted a graph but only used it as a flag;
  it now follows the graph's existing undirected neighbourhood within a bounded
  depth, while still reading records only from the owner-scoped memory store.
* ``LearningPipeline`` accepted an ontology but never read it; it now annotates
  a learned record with known concepts and typed relation *candidates* from the
  project's own extractor. It never writes to the ontology and never treats a
  candidate as a verified fact.

The tests use temporary SQLite stores and a fresh in-memory ontology/graph.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from core.character_learning_store import CharacterLearningStore
from core.entity import Entity, EntityType
from core.knowledge_graph import KnowledgeGraph
from core.learning_pipeline import (
    ONTOLOGY_ANNOTATED_FIELD,
    ONTOLOGY_CONCEPTS_FIELD,
    ONTOLOGY_ERROR_FIELD,
    ONTOLOGY_EXTRACTION_FIELD,
    ONTOLOGY_RELATION_CANDIDATES_FIELD,
    LearningPipeline,
)
from core.learning_records import SOURCE_USER
from core.long_term_memory import LongTermMemory
from core.memory_record import MemoryKind
from core.memory_retrieval import MAX_ENTITY_DEPTH, MemoryRetriever
from core.ontology import Ontology
from core.relation import Relation
from core.trusted_identity import TrustedIdentityError


def _memory(root: Path, owner: str = "fayd_al_ruh") -> LongTermMemory:
    return LongTermMemory(owner, root / f"{owner}.sqlite3")


def _store(root: Path, owner: str = "jarvis") -> CharacterLearningStore:
    return CharacterLearningStore(owner, reader=owner, root=root)


def _graph(*names: str) -> tuple[KnowledgeGraph, dict[str, Entity]]:
    graph = KnowledgeGraph()
    entities: dict[str, Entity] = {}
    for name in names:
        entity = Entity(EntityType.CONCEPT, name)
        graph.add_entity(entity)
        entities[name] = entity
    return graph, entities


def _link(graph: KnowledgeGraph, source: Entity, target: Entity, relation: str = "related_to") -> None:
    graph.add_relation(Relation(source.id, target.id, relation))


def _ontology() -> Ontology:
    ontology = Ontology()
    porosity = ontology.add_concept_once("porosity")
    permeability = ontology.add_concept_once("permeability")
    ontology.add_relation_once(porosity.id, permeability.id, "increases")
    return ontology


# -- graph-aware retrieval --------------------------------------------------
def test_direct_entity_retrieval_is_unchanged_without_a_graph(tmp_path) -> None:
    memory = _memory(tmp_path)
    linked = memory.capture(
        "a linked record", kind=MemoryKind.SEMANTIC, entities=("porosity",)
    )
    memory.capture("an unrelated record", kind=MemoryKind.SEMANTIC, entities=("flow",))

    assert MemoryRetriever(memory).by_entity("porosity") == (linked,)


def test_graph_assisted_retrieval_reaches_a_neighbour(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability")
    _link(graph, entities["porosity"], entities["permeability"])
    memory = _memory(tmp_path)
    memory.capture(
        "permeability is a flow property",
        kind=MemoryKind.SEMANTIC,
        entities=("permeability",),
    )

    assert MemoryRetriever(memory).by_entity("porosity") == ()
    assert len(MemoryRetriever(memory, graph=graph).by_entity("porosity")) == 1


def test_graph_entity_lookup_matches_case_insensitively(tmp_path) -> None:
    graph, entities = _graph("Porosity", "Permeability")
    _link(graph, entities["Porosity"], entities["Permeability"])
    memory = _memory(tmp_path)
    memory.capture("case-insensitive memory", kind=MemoryKind.SEMANTIC, entities=("permeability",))

    assert len(MemoryRetriever(memory, graph=graph).by_entity("porosity")) == 1


def test_traversal_depth_is_bounded_and_clamped(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability", "flow", "recovery")
    _link(graph, entities["porosity"], entities["permeability"])
    _link(graph, entities["permeability"], entities["flow"])
    _link(graph, entities["flow"], entities["recovery"])
    memory = _memory(tmp_path)
    memory.capture("flow memory", kind=MemoryKind.SEMANTIC, entities=("flow",))
    memory.capture("recovery memory", kind=MemoryKind.SEMANTIC, entities=("recovery",))
    retriever = MemoryRetriever(memory, graph=graph)

    assert retriever.by_entity("porosity", max_depth=0) == ()
    assert [record.content for record in retriever.by_entity("porosity", max_depth=1)] == []
    assert [record.content for record in retriever.by_entity("porosity", max_depth=2)] == [
        "flow memory"
    ]
    # The hard ceiling prevents a caller from asking for an unbounded expansion.
    assert [record.content for record in retriever.by_entity("porosity", max_depth=99)] == [
        "recovery memory",
        "flow memory",
    ]
    assert MAX_ENTITY_DEPTH == 3


def test_a_graph_cycle_terminates(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability")
    _link(graph, entities["porosity"], entities["permeability"])
    _link(graph, entities["permeability"], entities["porosity"])
    memory = _memory(tmp_path)
    memory.capture("one memory", kind=MemoryKind.SEMANTIC, entities=("permeability",))

    assert len(MemoryRetriever(memory, graph=graph).by_entity("porosity", max_depth=3)) == 1


def test_duplicate_paths_do_not_duplicate_a_record(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability", "flow", "recovery")
    _link(graph, entities["porosity"], entities["permeability"])
    _link(graph, entities["porosity"], entities["flow"])
    _link(graph, entities["permeability"], entities["recovery"])
    _link(graph, entities["flow"], entities["recovery"])
    memory = _memory(tmp_path)
    memory.capture("one shared memory", kind=MemoryKind.SEMANTIC, entities=("recovery",))

    found = MemoryRetriever(memory, graph=graph).by_entity("porosity", max_depth=2)
    assert [record.content for record in found] == ["one shared memory"]


def test_ordering_is_deterministic(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability", "flow")
    _link(graph, entities["porosity"], entities["permeability"])
    _link(graph, entities["porosity"], entities["flow"])
    memory = _memory(tmp_path)
    memory.capture("first", kind=MemoryKind.SEMANTIC, entities=("permeability",))
    memory.capture("second", kind=MemoryKind.SEMANTIC, entities=("flow",))
    retriever = MemoryRetriever(memory, graph=graph)

    first = tuple(record.record_id for record in retriever.by_entity("porosity"))
    second = tuple(record.record_id for record in retriever.by_entity("porosity"))
    assert first == second
    assert len(first) == 2


def test_graph_retrieval_is_read_only(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability")
    _link(graph, entities["porosity"], entities["permeability"])
    memory = _memory(tmp_path)
    memory.capture("memory", kind=MemoryKind.SEMANTIC, entities=("permeability",))
    before = (graph.entity_count, graph.relation_count, graph.evidence_count, graph.belief_count)

    MemoryRetriever(memory, graph=graph).by_entity("porosity")

    assert (graph.entity_count, graph.relation_count, graph.evidence_count, graph.belief_count) == before


def test_graph_derived_candidates_cannot_expose_another_owners_memory(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability")
    _link(graph, entities["porosity"], entities["permeability"])
    main_memory = _memory(tmp_path, "fayd_al_ruh")
    other_memory = _memory(tmp_path, "ultron")
    main_record = main_memory.capture(
        "main memory", kind=MemoryKind.SEMANTIC, entities=("permeability",)
    )
    other_memory.capture(
        "another owner's memory", kind=MemoryKind.SEMANTIC, entities=("permeability",)
    )

    found = MemoryRetriever(main_memory, graph=graph).by_entity("porosity")

    assert found == (main_record,)
    assert all(record.owner == "fayd_al_ruh" for record in found)


def test_natasha_memory_still_requires_private_authority(tmp_path) -> None:
    with pytest.raises(TrustedIdentityError):
        _memory(tmp_path, "natasha")


def test_relation_endpoint_lookup_still_works(tmp_path) -> None:
    graph, entities = _graph("porosity", "permeability")
    _link(graph, entities["porosity"], entities["permeability"])
    memory = _memory(tmp_path)
    record = memory.capture(
        "a relation-only memory",
        kind=MemoryKind.SEMANTIC,
        relations=(("porosity", "increases", "permeability"),),
    )

    assert MemoryRetriever(memory, graph=graph).by_entity("permeability") == (record,)


def test_a_graph_without_supported_methods_falls_back_to_direct_matching(tmp_path) -> None:
    memory = _memory(tmp_path)
    record = memory.capture("direct", kind=MemoryKind.SEMANTIC, entities=("porosity",))

    assert MemoryRetriever(memory, graph=object()).by_entity("porosity") == (record,)


def test_invalid_entity_and_depth_are_rejected(tmp_path) -> None:
    memory = _memory(tmp_path)
    retriever = MemoryRetriever(memory)
    with pytest.raises(ValueError):
        retriever.by_entity(1)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        retriever.by_entity("porosity", max_depth=-1)


# -- ontology annotation ----------------------------------------------------
def test_supported_ontology_reference_is_annotated(tmp_path) -> None:
    ontology = _ontology()
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=ontology)
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="what links porosity and permeability?",
        answer="porosity increases permeability",
    )

    assert outcome.stored
    metadata = outcome.stored[0].metadata
    assert metadata[ONTOLOGY_ANNOTATED_FIELD] is True
    labels = {item["label"] for item in metadata[ONTOLOGY_CONCEPTS_FIELD]}
    assert labels == {"porosity", "permeability"}
    candidates = metadata[ONTOLOGY_RELATION_CANDIDATES_FIELD]
    assert candidates[0]["source"] == "porosity"
    assert candidates[0]["relation_type"] == "increases"
    assert candidates[0]["target"] == "permeability"
    assert candidates[0]["relation_known"] is True
    assert metadata[ONTOLOGY_EXTRACTION_FIELD]["extracted"] == 1


def test_a_candidate_relation_type_missing_from_the_vocabulary_is_flagged(tmp_path) -> None:
    ontology = Ontology()
    ontology.add_concept_once("porosity")
    ontology.add_concept_once("permeability")
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=ontology)
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
    )

    candidate = outcome.stored[0].metadata[ONTOLOGY_RELATION_CANDIDATES_FIELD][0]
    assert candidate["relation_known"] is False


def test_unknown_text_is_reported_not_invented(tmp_path) -> None:
    ontology = _ontology()
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=ontology)
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="unrelated",
        answer="the weather is pleasant today",
    )

    metadata = outcome.stored[0].metadata
    assert metadata[ONTOLOGY_CONCEPTS_FIELD] == []
    assert metadata[ONTOLOGY_RELATION_CANDIDATES_FIELD] == []
    assert metadata[ONTOLOGY_EXTRACTION_FIELD]["single_concept"] == 1


def test_ontology_absence_preserves_the_legacy_record(tmp_path) -> None:
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path))
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
    )

    metadata = outcome.stored[0].metadata
    assert ONTOLOGY_ANNOTATED_FIELD not in metadata
    assert ONTOLOGY_CONCEPTS_FIELD not in metadata


def test_ontology_validation_does_not_mutate_the_ontology(tmp_path) -> None:
    ontology = _ontology()
    before_concepts = set(ontology.concepts)
    before_relations = set(ontology.relations)
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=ontology)

    pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
    )

    assert set(ontology.concepts) == before_concepts
    assert set(ontology.relations) == before_relations


def test_evidence_and_provenance_are_preserved(tmp_path) -> None:
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=_ontology())
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
        source_reference="field note",
        evidence=("ev-1", "ev-2"),
        source_character="jarvis",
        source_record_id="rec-1",
    )

    record = outcome.stored[0]
    assert record.evidence == ("ev-1", "ev-2")
    assert record.source_reference == "field note"
    assert record.source_character == "jarvis"
    assert record.source_record_id == "rec-1"


def test_ontology_candidates_are_not_presented_as_verified_facts(tmp_path) -> None:
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=_ontology())
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
    )

    record = outcome.stored[0]
    assert record.verification == "pending"
    assert record.learning_status == "provisional"
    assert "verified" not in record.metadata


def test_ontology_without_match_concepts_is_harmless(tmp_path) -> None:
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=object())
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
    )

    assert outcome.stored
    assert ONTOLOGY_ANNOTATED_FIELD not in outcome.stored[0].metadata


def test_a_broken_ontology_read_is_recorded_and_learning_still_succeeds(tmp_path) -> None:
    class BrokenOntology:
        def match_concepts(self, text: str):
            raise ValueError("broken ontology")

    pipeline = LearningPipeline("jarvis", store=_store(tmp_path), ontology=BrokenOntology())
    outcome = pipeline.learn(
        source_type=SOURCE_USER,
        question="q",
        answer="porosity increases permeability",
    )

    assert outcome.stored
    metadata = outcome.stored[0].metadata
    assert metadata[ONTOLOGY_ANNOTATED_FIELD] is False
    assert metadata[ONTOLOGY_ERROR_FIELD] == "ValueError"


def test_existing_pipeline_callers_remain_compatible(tmp_path) -> None:
    pipeline = LearningPipeline("jarvis", store=_store(tmp_path))
    outcome = pipeline.learn_from_user(
        question="q", statement="porosity increases permeability"
    )

    assert outcome.stored
    assert outcome.stored[0].owner == "jarvis"
