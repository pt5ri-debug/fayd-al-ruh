"""Phase 3-M.15A: reference validation at the memory boundary.

These tests exercise the real validator, the real ``MemorySession``, the real
SQLite store, the real promotion gate, and the real audit trail. A fake resolver
is used only where a graph view is the input under test; it is deliberately
owner-scoped and read-only, because a global ``KnowledgeGraph`` has no owner
visibility model and must be reported as unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

import pytest
from core.learning_audit import EVENT_MEMORY_MUTATION, LearningAudit
from core.learning_isolation import LearningAccessError, decide
from core.memory_api import open_session
from core.memory_contracts import (
    validate_reference_validation_policy,
    validate_reference_validation_result,
)
from core.memory_promotion import promote_memory_records
from core.memory_record import MemoryKind, MemoryRecord, make_memory_id
from core.memory_reference_validation import (
    STATUS_UNRESOLVED,
    STATUS_UNSUPPORTED,
    STATUS_VALID,
    GraphReferenceResolver,
    MemoryReferenceValidationError,
    MemoryReferenceValidator,
    ReferenceFinding,
    ReferenceValidationMode,
    ReferenceValidationPolicy,
    ReferenceValidationReport,
    _Resolution,
)


@dataclass
class _FakeResolver:
    visibility: str = "owner"
    owner: str = "jarvis"
    entities: set[str] = field(default_factory=lambda: {"porosity"})
    evidence: set[str] = field(default_factory=lambda: {"ev:ok"})
    relations: set[tuple[str, str, str]] = field(
        default_factory=lambda: {("porosity", "measures", "void_fraction")}
    )
    calls: list[tuple[str, str]] = field(default_factory=list)

    def resolve_entity(self, value: str) -> _Resolution:
        self.calls.append(("entity", value))
        if value in self.entities:
            return _Resolution(STATUS_VALID)
        return _Resolution(STATUS_UNRESOLVED, "unknown_entity")

    def resolve_relation(self, source: str, relation_type: str, target: str) -> _Resolution:
        self.calls.append(("relation", f"{source}:{relation_type}:{target}"))
        if (source, relation_type, target) in self.relations:
            return _Resolution(STATUS_VALID)
        return _Resolution(STATUS_UNRESOLVED, "unknown_relation")

    def resolve_evidence(self, value: str) -> _Resolution:
        self.calls.append(("evidence", value))
        if value in self.evidence:
            return _Resolution(STATUS_VALID)
        return _Resolution(STATUS_UNRESOLVED, "unknown_evidence")


class _BrokenResolver:
    visibility = "owner"
    owner = "jarvis"

    def resolve_entity(self, value: str) -> Any:
        raise RuntimeError(f"must not leak {value}")

    def resolve_relation(self, source: str, relation_type: str, target: str) -> Any:
        raise RuntimeError("relation failure")

    def resolve_evidence(self, value: str) -> Any:
        raise RuntimeError("evidence failure")


class _MalformedResolver(_BrokenResolver):
    def resolve_entity(self, value: str) -> Any:
        return None

    def resolve_relation(self, source: str, relation_type: str, target: str) -> Any:
        return "valid"


def _audit(tmp_path) -> LearningAudit:
    return LearningAudit(tmp_path / "audit")


def _session(tmp_path, actor: str, *, validator=None, mode="off"):
    return open_session(
        actor,
        data_root=tmp_path,
        audit=_audit(tmp_path),
        reference_validator=validator,
        reference_validation=mode,
    )


def _record(*, owner: str = "jarvis", content: str = "Reference target.", **kwargs) -> MemoryRecord:
    values: dict[str, Any] = {
        "record_id": make_memory_id(MemoryKind.SEMANTIC, content, owner=owner),
        "kind": MemoryKind.SEMANTIC,
        "content": content,
        "owner": owner,
        "source": "document",
        "confidence": 0.8,
    }
    values.update(kwargs)
    return MemoryRecord(**values)


def _mutations(audit: LearningAudit) -> list:
    return [event for event in audit.events(limit=1000) if event.kind == EVENT_MEMORY_MUTATION]


def test_explicit_validation_helper_is_read_only(tmp_path) -> None:
    resolver = _FakeResolver(entities=set(), evidence=set(), relations=set())
    session = _session(tmp_path, "jarvis", validator=MemoryReferenceValidator(resolver=resolver))
    report = session.validate_references(
        _record(entities=("unknown",)), mode="lenient"
    )
    assert report.unresolved == 1
    assert session.count() == 0
    assert session.last_reference_report is report


def test_off_mode_performs_no_resolver_or_record_lookups(tmp_path) -> None:
    resolver = _FakeResolver(entities=set(), evidence=set(), relations=set())
    session = _session(tmp_path, "jarvis", validator=MemoryReferenceValidator(resolver=resolver), mode="off")
    session.remember(
        "Off mode.",
        entities=("unknown",),
        relations=(("unknown", "measures", "missing"),),
        evidence_ids=("ev:missing",),
    )
    assert resolver.calls == []
    assert session.last_reference_report is None


def test_off_mode_does_not_even_call_a_record_lookup() -> None:
    calls: list[str] = []

    def lookup(record_id: str) -> MemoryRecord | None:
        calls.append(record_id)
        return None

    report = MemoryReferenceValidator().validate(
        _record(supersedes="mem:semantic:missing"),
        mode="off",
        owner="jarvis",
        record_lookup=lookup,
    )
    assert calls == []
    assert report.findings == ()
    assert report.fatal is False


def test_per_call_policy_overrides_the_session_default(tmp_path) -> None:
    resolver = _FakeResolver(entities=set(), evidence=set(), relations=set())
    strict = _session(
        tmp_path,
        "jarvis",
        validator=MemoryReferenceValidator(resolver=resolver),
        mode="strict",
    )
    strict.remember(
        "Per-call lenient override.", entities=("unknown",), reference_validation="lenient"
    )
    assert strict.count() == 1
    assert strict.last_reference_report is not None
    assert strict.last_reference_report.unresolved == 1

    off = strict.remember(
        "Per-call off override.", entities=("unknown",), reference_validation="off"
    )
    assert off.record_id
    assert strict.last_reference_report is None


def test_remember_contract_per_call_override_is_honoured(tmp_path) -> None:
    resolver = _FakeResolver(entities=set(), evidence=set(), relations=set())
    session = _session(
        tmp_path,
        "jarvis",
        validator=MemoryReferenceValidator(resolver=resolver),
        mode="strict",
    )
    record = _record(content="Contract lenient override.", entities=("unknown",))
    saved = session.remember_contract(record.to_primitive(), reference_validation="lenient")
    assert saved.record_id
    assert session.last_reference_report is not None
    assert session.last_reference_report.unresolved == 1


def test_lenient_reports_unresolved_and_permits_storage(tmp_path) -> None:
    resolver = _FakeResolver(entities={"known"}, evidence=set(), relations=set())
    session = _session(tmp_path, "jarvis", validator=MemoryReferenceValidator(resolver=resolver), mode="lenient")
    record = session.remember(
        "Lenient unresolved.",
        entities=("unknown",),
        evidence_ids=("ev:missing",),
    )
    assert session.count() == 1
    assert record.owner == "jarvis"
    report = session.last_reference_report
    assert report is not None
    assert report.ok is False
    assert report.unresolved == 2
    assert {finding.status for finding in report.findings} == {STATUS_UNRESOLVED}


def test_strict_rejects_unresolved_before_storage_and_emits_no_mutation(tmp_path) -> None:
    resolver = _FakeResolver(entities=set(), evidence=set(), relations=set())
    audit = _audit(tmp_path)
    session = open_session(
        "jarvis",
        data_root=tmp_path,
        audit=audit,
        reference_validator=MemoryReferenceValidator(resolver=resolver),
        reference_validation="strict",
    )
    before = len(_mutations(audit))
    with pytest.raises(MemoryReferenceValidationError) as error:
        session.remember("Strict rejected.", entities=("unknown",))
    assert session.count() == 0
    assert len(_mutations(audit)) == before
    assert "Strict rejected." not in str(error.value)
    assert error.value.report.unresolved == 1


def test_lenient_success_emits_one_mutation_audit_without_content(tmp_path) -> None:
    resolver = _FakeResolver()
    audit = _audit(tmp_path)
    session = open_session(
        "jarvis",
        data_root=tmp_path,
        audit=audit,
        reference_validator=MemoryReferenceValidator(resolver=resolver),
        reference_validation="lenient",
    )
    before = len(_mutations(audit))
    session.remember("Audit-safe content.", entities=("porosity",), evidence_ids=("ev:ok",))
    events = _mutations(audit)
    assert len(events) == before + 1
    assert all("Audit-safe content." not in event.detail for event in events)


def test_strict_rejection_leaves_no_content_in_any_audit_event(tmp_path) -> None:
    resolver = _FakeResolver(entities=set(), evidence=set(), relations=set())
    audit = _audit(tmp_path)
    session = open_session(
        "jarvis",
        data_root=tmp_path,
        audit=audit,
        reference_validator=MemoryReferenceValidator(resolver=resolver),
        reference_validation="strict",
    )
    with pytest.raises(MemoryReferenceValidationError):
        session.remember("Never audit this content.", entities=("unknown",))
    assert all("Never audit this content." not in event.detail for event in audit.events())


def test_unavailable_and_unresolved_remain_distinct() -> None:
    record = _record(entities=("unknown",), evidence_ids=("ev:missing",))
    no_resolver = MemoryReferenceValidator().validate(
        record, mode="lenient", owner="jarvis"
    )
    assert no_resolver.unresolved == 0
    assert no_resolver.unavailable == 2
    assert {finding.reason for finding in no_resolver.findings} == {"graph_resolver_unavailable"}

    scoped = MemoryReferenceValidator(resolver=_FakeResolver(entities=set(), evidence=set())).validate(
        record, mode="lenient", owner="jarvis"
    )
    assert scoped.unresolved == 2
    assert scoped.unavailable == 0


def test_strict_unavailable_fails_closed_by_default() -> None:
    record = _record(entities=("porosity",))
    report = MemoryReferenceValidator().validate(record, mode="strict", owner="jarvis")
    assert report.unavailable == 1
    assert report.fatal is True


def test_strict_can_be_explicitly_relaxed_for_unavailable() -> None:
    record = _record(entities=("porosity",))
    validator = MemoryReferenceValidator(fail_closed_unavailable=False)
    report = validator.validate(record, mode="strict", owner="jarvis")
    assert report.unavailable == 1
    assert report.fatal is False


def test_unsupported_metadata_is_reported_and_never_valid() -> None:
    record = _record(metadata={"belief_id": "belief:not-authoritative"})
    report = MemoryReferenceValidator().validate(
        record,
        mode="lenient",
        owner="jarvis",
        assess_unsupported=("metadata", "belief_id", "ontology_concept"),
    )
    assert report.unsupported == 3
    assert report.valid == 0
    assert all(finding.status == STATUS_UNSUPPORTED for finding in report.findings)
    assert all(finding.value == finding.field for finding in report.findings)


def test_unsupported_is_nonfatal_by_default_but_can_be_made_fatal() -> None:
    default = MemoryReferenceValidator().validate(
        _record(), mode="strict", owner="jarvis", assess_unsupported=("metadata",)
    )
    assert default.unsupported == 1
    assert default.fatal is False

    strict = MemoryReferenceValidator(fail_on_unsupported=True).validate(
        _record(), mode="strict", owner="jarvis", assess_unsupported=("metadata",)
    )
    assert strict.unsupported == 1
    assert strict.fatal is True


def test_valid_entity_relation_and_evidence_through_a_permitted_resolver() -> None:
    resolver = _FakeResolver()
    record = _record(
        entities=("porosity",),
        relations=(("porosity", "measures", "void_fraction"),),
        evidence_ids=("ev:ok",),
    )
    report = MemoryReferenceValidator(resolver=resolver).validate(
        record, mode="strict", owner="jarvis"
    )
    assert report.ok is True
    assert report.valid == 3
    assert report.fatal is False
    assert resolver.calls == [
        ("entity", "porosity"),
        ("relation", "porosity:measures:void_fraction"),
        ("evidence", "ev:ok"),
    ]


def test_unknown_entity_and_missing_relation_are_unresolved_not_inferred() -> None:
    resolver = _FakeResolver(entities={"porosity"}, relations=set())
    record = _record(
        entities=("porosity", "unknown"),
        relations=(("porosity", "measures", "void_fraction"),),
    )
    report = MemoryReferenceValidator(resolver=resolver).validate(
        record, mode="lenient", owner="jarvis"
    )
    assert [finding.status for finding in report.findings] == [
        STATUS_VALID,
        STATUS_UNRESOLVED,
        STATUS_UNRESOLVED,
    ]
    assert [finding.reason for finding in report.findings] == [
        "",
        "unknown_entity",
        "unknown_relation",
    ]


def test_unknown_evidence_is_unresolved() -> None:
    resolver = _FakeResolver(evidence=set())
    record = _record(evidence_ids=("ev:missing",))
    report = MemoryReferenceValidator(resolver=resolver).validate(
        record, mode="lenient", owner="jarvis"
    )
    assert report.findings[0].status == STATUS_UNRESOLVED
    assert report.findings[0].reason == "unknown_evidence"


def test_malformed_relation_shape_is_invalid() -> None:
    record = _record(relations=(("only", "two"), ("", "measures", "target")))  # type: ignore[arg-type]
    report = MemoryReferenceValidator(resolver=_FakeResolver()).validate(
        record, mode="lenient", owner="jarvis"
    )
    assert report.invalid == 2
    assert {finding.reason for finding in report.findings} == {
        "malformed_relation",
        "missing_relation_component",
    }


def test_strict_treats_a_malformed_relation_as_fatal() -> None:
    report = MemoryReferenceValidator().validate(
        _record(
            content="Malformed relation.",
            relations=(("only", "two"),),  # type: ignore[arg-type]
        ),
        mode="strict",
        owner="jarvis",
    )
    assert report.invalid == 1
    assert report.fatal is True


def test_same_owner_supersession_is_valid(tmp_path) -> None:
    session = _session(tmp_path, "jarvis", mode="strict")
    old = session.remember("Old memory.", kind=MemoryKind.SEMANTIC)
    new = _record(content="New memory.", supersedes=old.record_id)
    saved = session.remember_contract(new.to_primitive())
    assert saved.supersedes == old.record_id
    assert session.last_reference_report is not None
    assert session.last_reference_report.valid == 1


def test_missing_same_owner_reference_is_unresolved_and_rejected(tmp_path) -> None:
    session = _session(tmp_path, "jarvis", mode="strict")
    new = _record(content="Missing predecessor.", supersedes="mem:semantic:not-here")
    with pytest.raises(MemoryReferenceValidationError) as error:
        session.remember_contract(new.to_primitive())
    assert session.count() == 0
    assert error.value.report.unresolved == 1
    assert error.value.report.findings[0].owner_scope == "own"


def test_cross_owner_supersession_is_never_resolved_through_the_other_store(tmp_path) -> None:
    vision = _session(tmp_path, "vision")
    foreign = vision.remember("Vision memory.", kind=MemoryKind.SEMANTIC)
    jarvis = _session(tmp_path, "jarvis", mode="strict")
    record = _record(content="Jarvis predecessor.", supersedes=foreign.record_id)
    with pytest.raises(MemoryReferenceValidationError) as error:
        jarvis.remember_contract(record.to_primitive())
    assert jarvis.count() == 0
    assert error.value.report.unresolved == 1


def test_graph_membership_never_changes_authorization(tmp_path) -> None:
    resolver = _FakeResolver(owner="vision", entities={"private_memory"})
    record = _record(owner="vision", entities=("private_memory",))
    report = MemoryReferenceValidator(resolver=resolver).validate(
        record, mode="strict", owner="vision"
    )
    assert report.ok is True
    assert decide("jarvis", "vision").allowed is False
    with pytest.raises(LearningAccessError):
        _session(tmp_path, "jarvis").recall("memory", owner="vision")


def test_resolver_exception_is_unavailable_not_valid(tmp_path) -> None:
    resolver = _BrokenResolver()
    record = _record(
        content="Resolver secret content.",
        entities=("secret_entity",),
        relations=(("a", "measures", "b"),),
        evidence_ids=("ev:secret",),
    )
    report = MemoryReferenceValidator(resolver=resolver).validate(
        record, mode="lenient", owner="jarvis"
    )
    assert report.valid == 0
    assert report.unavailable == 3
    assert {finding.reason for finding in report.findings} == {"resolver_failed"}
    assert "Resolver secret content." not in report.to_primitive().__repr__()

    session = _session(
        tmp_path,
        "jarvis",
        validator=MemoryReferenceValidator(resolver=resolver),
        mode="strict",
    )
    with pytest.raises(MemoryReferenceValidationError):
        session.remember("Strict resolver failure.", entities=("secret_entity",))
    assert session.count() == 0


def test_malformed_resolver_result_is_unavailable_not_valid() -> None:
    report = MemoryReferenceValidator(resolver=_MalformedResolver()).validate(
        _record(entities=("porosity",), relations=(("porosity", "measures", "void_fraction"),)),
        mode="lenient",
        owner="jarvis",
    )
    assert report.valid == 0
    assert report.unavailable == 2
    assert {finding.reason for finding in report.findings} == {"invalid_resolver_result"}


def test_record_lookup_exception_is_unavailable_not_valid() -> None:
    def broken_lookup(record_id: str) -> MemoryRecord | None:
        raise RuntimeError(f"secret lookup {record_id}")

    report = MemoryReferenceValidator().validate(
        _record(supersedes="mem:semantic:missing"),
        mode="lenient",
        owner="jarvis",
        record_lookup=broken_lookup,
    )
    assert report.valid == 0
    assert report.unavailable == 1
    assert report.findings[0].reason == "record_lookup_failed"
    assert "secret lookup" not in report.to_primitive().__repr__()


def test_resolver_owner_mismatch_is_unavailable() -> None:
    resolver = _FakeResolver(owner="vision", entities={"porosity"})
    report = MemoryReferenceValidator(resolver=resolver).validate(
        _record(entities=("porosity",)), mode="lenient", owner="jarvis"
    )
    assert report.unavailable == 1
    assert report.findings[0].reason == "graph_resolver_unavailable"


def test_raw_global_graph_is_unavailable_not_authoritative() -> None:
    class _Graph:
        entities: ClassVar[dict] = {"e": type("E", (), {"id": "e", "name": "porosity"})()}
        relations: ClassVar[dict] = {}

        def get_entity(self, value):
            return self.entities.get(value)

    record = _record(entities=("porosity",))
    raw = MemoryReferenceValidator(resolver=GraphReferenceResolver(_Graph(), owner="jarvis"))
    report = raw.validate(record, mode="lenient", owner="jarvis")
    assert report.unavailable == 1

    scoped = MemoryReferenceValidator(
        resolver=GraphReferenceResolver(_Graph(), owner="jarvis", visibility="owner")
    )
    report = scoped.validate(record, mode="lenient", owner="jarvis")
    assert report.valid == 1


def test_validation_never_mutates_the_graph() -> None:
    class _Entity:
        id = "porosity"
        name = "porosity"

    class _Graph:
        entities: ClassVar[dict] = {"porosity": _Entity()}
        relations: ClassVar[dict] = {}

        def get_entity(self, value):
            return self.entities.get(value)

    graph = _Graph()
    before = dict(graph.entities)
    MemoryReferenceValidator(
        resolver=GraphReferenceResolver(graph, owner="jarvis", visibility="owner")
    ).validate(_record(entities=("porosity",)), mode="strict", owner="jarvis")
    assert graph.entities == before


def test_strict_failure_writes_nothing_and_has_a_safe_error() -> None:
    record = _record(
        content="The secret content must not leak.",
        entities=("unknown",),
        evidence_ids=("ev:missing",),
    )
    report = MemoryReferenceValidator().validate(record, mode="strict", owner="jarvis")
    assert report.fatal is True
    error = MemoryReferenceValidationError(report)
    assert "The secret content" not in str(error)
    assert "unavailable" in str(error)


def test_report_normalises_a_string_mode_and_findings_for_serialisation() -> None:
    report = ReferenceValidationReport(
        mode="lenient",  # type: ignore[arg-type]
        findings=[ReferenceFinding("entities", "unknown", STATUS_UNRESOLVED)],  # type: ignore[arg-type]
    )
    assert report.mode is ReferenceValidationMode.LENIENT
    assert isinstance(report.findings, tuple)
    assert report.to_primitive()["mode"] == "lenient"


def test_validation_report_and_policy_fit_their_versioned_contracts() -> None:
    report = ReferenceValidationReport(
        mode=ReferenceValidationMode.LENIENT,
        findings=(
            ReferenceFinding("entities", "unknown", STATUS_UNRESOLVED, "unknown_entity", "owner_resolver"),
        ),
    )
    validate_reference_validation_result(report.to_primitive())
    policy = ReferenceValidationPolicy(
        mode=ReferenceValidationMode.STRICT,
        assess_unsupported=("metadata",),
    )
    validate_reference_validation_policy(policy.to_primitive())
    with pytest.raises(ValueError):
        validate_reference_validation_result({**report.to_primitive(), "unknown": True})


def _verified_character_record(root, *, entities=(), evidence_ids=()):
    from core.memory_management import MemoryManager, PersonalityMemoryRegistry

    memory = PersonalityMemoryRegistry(data_root=root).owner_memory("vision", reader="vision")
    record = memory.capture(
        "Promotion source.",
        kind=MemoryKind.SEMANTIC,
        source="document",
        confidence=0.8,
        entities=entities,
        evidence_ids=evidence_ids,
    )
    MemoryManager(memory).verify(record.record_id)
    return memory.get(record.record_id)


def test_promotion_strict_failure_inserts_nothing_and_audits_no_mutation(tmp_path) -> None:
    from core.memory_api import open_session

    source = _verified_character_record(tmp_path, entities=("unknown",))
    audit = _audit(tmp_path)
    main = open_session(
        "fayd_al_ruh",
        data_root=tmp_path,
        audit=audit,
        reference_validation="strict",
    )
    before = len(_mutations(audit))
    outcome = main.promote(
        {"source_owner": "vision", "record_ids": [source.record_id], "evidence": ["doc:1"]}
    )
    assert outcome.count == 0
    assert len(outcome.refused) == 1
    assert main.count(owner="fayd_al_ruh") == 0
    assert len(_mutations(audit)) == before


def test_promotion_keeps_existing_idempotency_and_conflict_behaviour(tmp_path) -> None:
    from core.memory_api import open_session

    source = _verified_character_record(tmp_path)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=_audit(tmp_path))
    request = {"source_owner": "vision", "record_ids": [source.record_id], "evidence": ["doc:1"]}
    first = main.promote(request)
    second = main.promote(request)
    assert first.count == 1
    assert second.count == 0
    assert len(second.skipped) == 1


def test_validation_does_not_bypass_natasha_privacy(tmp_path) -> None:
    from core.trusted_identity import issue_trusted_actor
    from core.trusted_identity_bootstrap import trusted_test_issuer

    authority = issue_trusted_actor("natasha", source="test", issuer=trusted_test_issuer())
    natasha = open_session("natasha", data_root=tmp_path, audit=_audit(tmp_path), authority=authority)
    natasha.remember("Private memory.", kind=MemoryKind.SEMANTIC)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=_audit(tmp_path))
    with pytest.raises(LearningAccessError):
        main.recall("private", owner="natasha")


def test_existing_v1_record_and_schema_remain_unchanged() -> None:
    from core.memory_contracts import load_contract, validate_record

    schema = load_contract("MemoryRecord.v1")
    record = _record()
    payload = validate_record(record.to_primitive())
    assert "contract_version" in payload
    assert "ontology_concepts" not in schema["properties"]
    assert "belief_ids" not in schema["properties"]


def test_promotion_direct_call_accepts_optional_validator(tmp_path) -> None:
    from core.memory_management import PersonalityMemoryRegistry

    source = _verified_character_record(tmp_path)
    outcome = promote_memory_records(
        "fayd_al_ruh",
        "vision",
        registry=PersonalityMemoryRegistry(data_root=tmp_path),
        record_ids=[source.record_id],
        evidence=["doc:1"],
        reference_validator=MemoryReferenceValidator(),
        reference_validation="lenient",
    )
    assert outcome.count == 1
    assert len(outcome.validation_reports) == 1
