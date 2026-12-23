"""The integration engine: transactional writes, honest refusals, preserved conflict."""

from __future__ import annotations

import copy
import threading
import time

import pytest
from core.belief import Belief, BeliefStatus
from core.entity import Entity, EntityType
from core.evidence import Evidence
from core.knowledge_graph import KnowledgeGraph
from core.knowledge_integration import (
    IntegrationRecord,
    KnowledgeIntegrator,
)
from core.knowledge_validation import (
    KnowledgeClaim,
    KnowledgeValidator,
    ValidationVerdict,
)
from core.relation import Relation


def _evidence(source: str = "SPE", strength: float = 0.9) -> Evidence:
    return Evidence(description=f"note from {source}", source=source, supports=True, strength=strength)


def _claim(source="porosity", relation="increases", target="permeability", **kwargs) -> KnowledgeClaim:
    kwargs.setdefault("evidence", (_evidence(),))
    kwargs.setdefault("confidence", 0.8)
    return KnowledgeClaim(source, relation, target, **kwargs)


# -- the happy path -------------------------------------------------------


def test_an_accepted_claim_is_written_and_reported():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator()
    record = integrator.integrate(_claim(), graph)
    assert record.stored is True
    assert record.verdict == ValidationVerdict.ACCEPTED.value
    assert len(graph.entities) == 2
    assert len(graph.relations) == 1
    assert len(graph.evidence) == 1
    assert record.relation_id
    assert "* update_graph" in record.describe()


def test_a_second_identical_claim_reinforces_rather_than_duplicates():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator()
    first = integrator.integrate(_claim(confidence=0.6), graph)
    before = graph.get_relation(first.relation_id).confidence
    second = integrator.integrate(_claim(confidence=0.9, evidence=(_evidence("OnePetro"),)), graph)
    assert len(graph.relations) == 1
    assert second.relation_id == first.relation_id
    relation = graph.get_relation(first.relation_id)
    # Reinforced: the merged confidence is the stronger of the two, and the
    # second item's evidence is appended rather than replacing the first's.
    assert relation.confidence >= before
    assert len(relation.evidence_ids) == 2


def test_entities_are_reused_by_name_across_claims():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator()
    integrator.integrate(_claim(), graph)
    integrator.integrate(_claim(relation="measures", source="porosity", target="grain_density"), graph)
    names = sorted(entity.name for entity in graph.entities.values())
    assert names == ["grain_density", "permeability", "porosity"]
    assert len(graph.entities) == 3


# -- refusals -------------------------------------------------------------


def test_an_unsupported_claim_is_not_stored_and_creates_no_entities():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator()
    record = integrator.integrate(KnowledgeClaim("a", "causes", "b"), graph)
    assert record.stored is False
    assert record.verdict == ValidationVerdict.NEEDS_REVIEW.value
    assert len(graph.entities) == 0
    assert len(graph.relations) == 0


def test_a_structurally_broken_claim_is_rejected():
    graph = KnowledgeGraph()
    record = KnowledgeIntegrator().integrate(KnowledgeClaim("", "causes", "b", evidence=(_evidence(),)), graph)
    assert record.stored is False
    assert record.verdict == ValidationVerdict.REJECTED.value
    assert len(graph.entities) == 0


# -- conflicts ------------------------------------------------------------


def test_a_conflicting_claim_is_stored_beside_the_one_it_opposes():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator()
    integrator.integrate(_claim("porosity", "increases", "permeability"), graph)
    record = integrator.integrate(_claim("porosity", "reduces", "permeability"), graph)
    assert record.stored is True
    assert record.conflict is True
    # Both relations are kept -- nothing is deleted.
    assert len(graph.relations) == 2
    types = {relation.relation_type for relation in graph.relations.values()}
    assert types == {"increases", "reduces"}


# -- transactional rollback -----------------------------------------------


class _BoomValidator(KnowledgeValidator):
    def validate(self, claim, *, graph=None, now=None):  # type: ignore[override]
        raise RuntimeError("validator boom")


def test_a_failing_step_rolls_the_graph_back_exactly():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator(validator=_BoomValidator())
    record = integrator.integrate(_claim(), graph)
    assert record.rolled_back is True
    assert "RuntimeError" in record.error
    assert len(graph.entities) == 0
    assert len(graph.relations) == 0
    assert len(graph.evidence) == 0


def test_rollback_leaves_a_prior_write_untouched():
    graph = KnowledgeGraph()
    good = KnowledgeIntegrator()
    good.integrate(_claim(), graph)
    before = (len(graph.entities), len(graph.relations), len(graph.evidence))

    failing = KnowledgeIntegrator(validator=_BoomValidator())
    failing.integrate(_claim("x", "causes", "y"), graph)
    assert (len(graph.entities), len(graph.relations), len(graph.evidence)) == before


def _populated_graph() -> tuple[KnowledgeGraph, Entity, Entity, Evidence, Evidence, Relation, Belief]:
    graph = KnowledgeGraph()
    source = Entity(EntityType.CONCEPT, "porosity", properties={"grade": "A"})
    target = Entity(EntityType.CONCEPT, "permeability", properties={"grade": "B"})
    graph.add_entity(source)
    graph.add_entity(target)
    first_evidence = Evidence("first measurement", "SPE", strength=0.8)
    second_evidence = Evidence("second measurement", "OnePetro", strength=0.7)
    graph.add_evidence(first_evidence)
    graph.add_evidence(second_evidence)
    belief = Belief(
        "porosity increases permeability",
        confidence=0.6,
        status=BeliefStatus.PROVISIONAL,
    )
    belief.add_evidence(first_evidence)
    graph.add_belief(belief)
    relation = Relation(
        source.id,
        target.id,
        "increases",
        confidence=0.6,
        belief_id=belief.id,
        evidence_ids=[first_evidence.id],
        metadata={"source": "seed"},
    )
    graph.add_relation(relation)
    return graph, source, target, first_evidence, second_evidence, relation, belief


def _graph_state(graph: KnowledgeGraph):
    return (
        copy.deepcopy(graph.entities),
        copy.deepcopy(graph.relations),
        copy.deepcopy(graph.evidence),
        copy.deepcopy(graph.beliefs),
    )


class _MutatingBoomValidator(KnowledgeValidator):
    def validate(self, claim, *, graph=None, now=None):  # type: ignore[override]
        assert graph is not None
        entity = next(iter(graph.entities.values()))
        entity.name = "mutated entity"
        entity.set_property("mutated", True)
        relation = next(iter(graph.relations.values()))
        relation.set_confidence(0.01)
        evidence = next(iter(graph.evidence.values()))
        evidence.description = "mutated evidence"
        relation.add_evidence(evidence.id)
        belief = next(iter(graph.beliefs.values()))
        belief.set_confidence(0.02)
        belief.set_status(BeliefStatus.SUSPENDED)
        graph.add_entity(Entity(EntityType.CONCEPT, "partial entity"))
        raise RuntimeError("validator mutated the graph then failed")


def test_integrator_rollback_is_deep_equal():
    graph, *_ = _populated_graph()
    before = _graph_state(graph)

    record = KnowledgeIntegrator(validator=_MutatingBoomValidator()).integrate(
        _claim(), graph
    )

    assert record.rolled_back is True
    assert _graph_state(graph) == before
    assert "mutated" not in next(iter(graph.entities.values())).properties


def test_failure_after_existing_entity_mutation_restores_original_state():
    graph, source, *_ = _populated_graph()

    class _EntityBoomValidator(KnowledgeValidator):
        def validate(self, claim, *, graph=None, now=None):  # type: ignore[override]
            source.name = "wrong name"
            source.set_property("wrong", "value")
            raise RuntimeError("entity mutation then failure")

    KnowledgeIntegrator(validator=_EntityBoomValidator()).integrate(_claim(), graph)

    assert source.name == "porosity"
    assert source.properties == {"grade": "A"}
    assert "wrong" not in source.properties


def test_failure_after_relation_evidence_and_belief_mutation_leaves_no_partial_change():
    graph, source, target, first, _second, relation, belief = _populated_graph()
    new_evidence = _evidence("new source")

    class _PostWriteBoomIntegrator(KnowledgeIntegrator):
        def _write_relation(self, *args, **kwargs):
            super()._write_relation(*args, **kwargs)
            raise RuntimeError("failure after relation reinforcement")

    record = _PostWriteBoomIntegrator().integrate(
        _claim(confidence=0.95, evidence=(new_evidence,)), graph
    )

    assert record.rolled_back is True
    assert relation.confidence == 0.6
    assert relation.evidence_ids == [first.id]
    assert belief.confidence == 0.6
    assert belief.status is BeliefStatus.PROVISIONAL
    assert new_evidence.id not in graph.evidence
    assert source.name == "porosity"
    assert target.name == "permeability"


def test_rollback_does_not_erase_unrelated_concurrent_graph_change():
    graph = KnowledgeGraph()
    started = threading.Event()
    attempted = threading.Event()
    unrelated = Entity(EntityType.CONCEPT, "unrelated concurrent entity")
    errors: list[BaseException] = []

    class _ConcurrentBoomValidator(KnowledgeValidator):
        def validate(self, claim, *, graph=None, now=None):  # type: ignore[override]
            started.set()
            if not attempted.wait(timeout=2):
                raise RuntimeError("the concurrent writer never started")
            time.sleep(0.02)
            raise RuntimeError("transaction failed")

    def add_unrelated() -> None:
        try:
            started.wait(timeout=2)
            attempted.set()
            graph.add_entity(unrelated)
        except BaseException as error:  # pragma: no cover - reported below
            errors.append(error)

    writer = threading.Thread(target=add_unrelated)
    writer.start()
    record = KnowledgeIntegrator(validator=_ConcurrentBoomValidator()).integrate(
        _claim(), graph
    )
    writer.join(timeout=2)

    assert record.rolled_back is True
    assert not writer.is_alive()
    assert errors == []
    assert unrelated.id in graph.entities


def test_successful_integration_remains_behaviorally_compatible():
    graph = KnowledgeGraph()
    record = KnowledgeIntegrator().integrate(_claim(), graph)

    assert record.stored is True
    assert record.rolled_back is False
    assert len(graph.entities) == 2
    assert len(graph.relations) == 1
    assert len(graph.evidence) == 1


def test_rolled_back_integration_never_reports_a_successful_event():
    graph, *_ = _populated_graph()
    seen: list[IntegrationRecord] = []

    record = KnowledgeIntegrator(
        validator=_MutatingBoomValidator(), on_event=seen.append
    ).integrate(_claim(), graph)

    assert record.stored is False
    assert record.rolled_back is True
    assert len(seen) == 1
    assert seen[0].stored is False
    assert seen[0].rolled_back is True


# -- learner wiring -------------------------------------------------------


class _Learner:
    def __init__(self):
        self.calls = []

    def observe_relation(self, source, target, relation_type, confidence=0.5):
        self.calls.append((source, target, relation_type))
        return object()


def test_an_accepted_claim_with_labels_reaches_the_concept_learner():
    graph = KnowledgeGraph()
    learner = _Learner()
    integrator = KnowledgeIntegrator(learner=learner)
    integrator.integrate(
        _claim(source_label="porosity", target_label="permeability"), graph
    )
    assert learner.calls == [("porosity", "permeability", "increases")]


def test_a_claim_without_labels_does_not_reach_the_learner():
    graph = KnowledgeGraph()
    learner = _Learner()
    KnowledgeIntegrator(learner=learner).integrate(_claim(), graph)
    assert learner.calls == []


# -- history and observers ------------------------------------------------


def test_history_is_recorded_and_bounded():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator(history_limit=2)
    for index in range(4):
        integrator.integrate(_claim(target=f"t{index}"), graph)
    assert len(integrator.history) == 2


def test_an_observer_sees_each_record():
    seen: list[IntegrationRecord] = []
    integrator = KnowledgeIntegrator(on_event=seen.append)
    integrator.integrate(_claim(), KnowledgeGraph())
    assert len(seen) == 1
    assert seen[0].stored is True


def test_a_raising_observer_never_breaks_the_write():
    def boom(_record):
        raise RuntimeError("observer failed")

    graph = KnowledgeGraph()
    record = KnowledgeIntegrator(on_event=boom).integrate(_claim(), graph)
    assert record.stored is True


def test_describe_counts_attempts_and_conflicts():
    graph = KnowledgeGraph()
    integrator = KnowledgeIntegrator()
    integrator.integrate(_claim(), graph)
    integrator.integrate(_claim(relation="reduces"), graph)
    text = integrator.describe()
    assert "2 attempt(s)" in text
    assert "1 conflict(s)" in text


def test_record_to_primitive_is_json_safe():
    record = KnowledgeIntegrator().integrate(_claim(), KnowledgeGraph())
    payload = record.to_primitive()
    assert payload["stored"] is True
    assert isinstance(payload["steps"], list)


def test_a_negative_history_limit_is_refused():
    with pytest.raises(ValueError):
        KnowledgeIntegrator(history_limit=-1)
