"""Reference validation at the Unified Memory API boundary.

This module answers a narrow question: **does a memory reference point at
something the caller is allowed to know exists?** It is deliberately not an
authorization layer. ``core.learning_isolation`` remains the only owner policy
and ``core.memory_api.MemorySession`` remains the only application mutation
boundary.

The distinction between the four non-valid outcomes is intentional:

* ``unresolved`` -- the lookup was available and no matching object exists;
* ``unavailable`` -- the lookup could not be performed here;
* ``invalid`` -- the reference itself is malformed or ambiguous;
* ``unsupported`` -- the field is not a formal reference in ``MemoryRecord.v1``.

A graph reference is accepted only through an explicitly supplied,
owner-scoped, read-only resolver. The shared ``KnowledgeGraph`` has no owner
visibility model, so a raw graph is reported as ``unavailable`` rather than
silently treated as authoritative. This is the honest boundary required by the
Phase 3-M.15 privacy review.

Reference validation never creates graph entities, relations, evidence, memory
records, ontology concepts, or owner metadata.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from functools import partial
from typing import Any, Protocol

from core.learning_isolation import owner_for
from core.memory_record import MemoryRecord

MODE_OFF = "off"
MODE_LENIENT = "lenient"
MODE_STRICT = "strict"

STATUS_VALID = "valid"
STATUS_INVALID = "invalid"
STATUS_UNRESOLVED = "unresolved"
STATUS_UNAVAILABLE = "unavailable"
STATUS_UNSUPPORTED = "unsupported"

STATUSES: tuple[str, ...] = (
    STATUS_VALID,
    STATUS_INVALID,
    STATUS_UNRESOLVED,
    STATUS_UNAVAILABLE,
    STATUS_UNSUPPORTED,
)

#: Fields whose reference semantics are established by ``MemoryRecord.v1`` and
#: for which an actual read-only lookup exists here.
SUPPORTED_FIELDS: tuple[str, ...] = (
    "entities",
    "relations",
    "evidence_ids",
    "supersedes",
    "superseded_by",
)

#: Fields the API may be explicitly asked to assess, but which are not
#: authoritative references in v1. They are always reported ``unsupported``.
OPAQUE_FIELDS: tuple[str, ...] = (
    "metadata",
    "source_reference",
    "task_refs",
    "tags",
    "ontology_concept",
    "belief_id",
)


class ReferenceValidationMode(str, Enum):
    """Whether, and how, a caller wants reference validation performed."""

    OFF = MODE_OFF
    LENIENT = MODE_LENIENT
    STRICT = MODE_STRICT


def resolve_mode(value: ReferenceValidationMode | str | None) -> ReferenceValidationMode:
    """Resolve a mode string, rejecting an unknown one rather than guessing."""
    if value is None:
        return ReferenceValidationMode.OFF
    if isinstance(value, ReferenceValidationMode):
        return value
    return ReferenceValidationMode(str(value).strip().lower())


@dataclass(frozen=True)
class ReferenceFinding:
    """One inspected reference. It never carries memory content or secrets."""

    field: str
    value: str
    status: str
    reason: str = ""
    owner_scope: str = ""

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"Unknown reference finding status {self.status!r}.")
        if not self.field.strip():
            raise ValueError("A reference finding needs a field name.")

    def to_primitive(self) -> dict[str, str]:
        return {
            "field": self.field,
            "value": self.value,
            "status": self.status,
            "reason": self.reason,
            "owner_scope": self.owner_scope,
        }

    def describe(self) -> str:
        suffix = f" ({self.reason})" if self.reason else ""
        return f"{self.field}={self.value!r}: {self.status}{suffix}"


@dataclass(frozen=True)
class ReferenceValidationReport:
    """The bounded result of one validation pass.

    ``ok`` means every inspected reference was ``valid`` and no unsupported
    field was requested. It is a data-quality verdict, not an authorization
    decision.
    """

    mode: ReferenceValidationMode = ReferenceValidationMode.OFF
    findings: tuple[ReferenceFinding, ...] = ()
    fail_closed_unavailable: bool = True
    fail_on_unsupported: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "mode", resolve_mode(self.mode))
        object.__setattr__(self, "findings", tuple(self.findings))

    @property
    def checked(self) -> int:
        return sum(1 for finding in self.findings if finding.status != STATUS_UNSUPPORTED)

    @property
    def valid(self) -> int:
        return sum(1 for finding in self.findings if finding.status == STATUS_VALID)

    @property
    def invalid(self) -> int:
        return sum(1 for finding in self.findings if finding.status == STATUS_INVALID)

    @property
    def unresolved(self) -> int:
        return sum(1 for finding in self.findings if finding.status == STATUS_UNRESOLVED)

    @property
    def unavailable(self) -> int:
        return sum(1 for finding in self.findings if finding.status == STATUS_UNAVAILABLE)

    @property
    def unsupported(self) -> int:
        return sum(1 for finding in self.findings if finding.status == STATUS_UNSUPPORTED)

    @property
    def ok(self) -> bool:
        return all(finding.status == STATUS_VALID for finding in self.findings)

    @property
    def fatal(self) -> bool:
        """Whether strict mode must reject the proposed write."""
        if self.mode is not ReferenceValidationMode.STRICT:
            return False
        if self.invalid or self.unresolved:
            return True
        if self.fail_closed_unavailable and self.unavailable:
            return True
        if self.fail_on_unsupported and self.unsupported:
            return True
        return False

    def to_primitive(self) -> dict[str, Any]:
        return {
            "contract_version": "1.0",
            "mode": self.mode.value,
            "checked": self.checked,
            "findings": [finding.to_primitive() for finding in self.findings],
            "valid": self.valid,
            "invalid": self.invalid,
            "unresolved": self.unresolved,
            "unavailable": self.unavailable,
            "unsupported": self.unsupported,
            "ok": self.ok,
            "fail_closed_unavailable": self.fail_closed_unavailable,
            "fail_on_unsupported": self.fail_on_unsupported,
        }

    def describe(self) -> str:
        if self.mode is ReferenceValidationMode.OFF:
            return "reference validation is off"
        return (
            f"reference validation {self.mode.value}: {self.checked} checked, "
            f"{self.valid} valid, {self.invalid} invalid, {self.unresolved} unresolved, "
            f"{self.unavailable} unavailable, {self.unsupported} unsupported"
        )


@dataclass(frozen=True)
class ReferenceValidationPolicy:
    """A serialisable policy for one validation context."""

    mode: ReferenceValidationMode = ReferenceValidationMode.OFF
    fail_closed_unavailable: bool = True
    fail_on_unsupported: bool = False
    assess_unsupported: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "mode", resolve_mode(self.mode))
        object.__setattr__(
            self,
            "assess_unsupported",
            tuple(str(item).strip() for item in self.assess_unsupported if str(item).strip()),
        )

    def to_primitive(self) -> dict[str, Any]:
        return {
            "contract_version": "1.0",
            "mode": self.mode.value,
            "fail_closed_unavailable": self.fail_closed_unavailable,
            "fail_on_unsupported": self.fail_on_unsupported,
            "assess_unsupported": list(self.assess_unsupported),
        }


class MemoryReferenceValidationError(ValueError):
    """A strict validation rejection carrying its structured report."""

    def __init__(self, report: ReferenceValidationReport) -> None:
        self.report = report
        super().__init__(report.describe())


@dataclass(frozen=True)
class _Resolution:
    status: str
    reason: str = ""

    @property
    def valid(self) -> bool:
        return self.status == STATUS_VALID


class ReferenceResolver(Protocol):
    """A read-only, explicitly scoped resolver.

    ``visibility`` must be ``"owner"`` and ``owner`` must match the memory
    owner being validated. A resolver that cannot honestly state that scope must
    report ``unavailable`` instead of pretending to be authoritative.
    """

    @property
    def visibility(self) -> str: ...

    @property
    def owner(self) -> str: ...

    def resolve_entity(self, value: str) -> _Resolution: ...

    def resolve_relation(self, source: str, relation_type: str, target: str) -> _Resolution: ...

    def resolve_evidence(self, value: str) -> _Resolution: ...


@dataclass(frozen=True)
class GraphReferenceResolver:
    """A thin read-only adapter over an existing graph object.

    This does **not** make a global graph owner-scoped. The caller must pass a
    graph view whose visibility is already limited to ``owner`` and set
    ``visibility="owner"`` explicitly. Passing a raw global graph should leave
    ``visibility`` at its safe ``"unavailable"`` default.
    """

    graph: Any
    owner: str
    visibility: str = STATUS_UNAVAILABLE

    def _scope_ok(self) -> bool:
        return self.visibility == "owner" and bool(self.owner.strip())

    def _unavailable(self, reason: str) -> _Resolution:
        return _Resolution(STATUS_UNAVAILABLE, reason)

    def resolve_entity(self, value: str) -> _Resolution:
        if not self._scope_ok():
            return self._unavailable("graph_visibility_unavailable")
        graph = self.graph
        get_entity = getattr(graph, "get_entity", None)
        if callable(get_entity):
            try:
                entity = get_entity(value)
            except (AttributeError, KeyError, TypeError, ValueError):
                return self._unavailable("graph_lookup_failed")
            if entity is not None:
                return _Resolution(STATUS_VALID)
        entities = getattr(graph, "entities", None)
        if isinstance(entities, Mapping):
            matches = [
                entity
                for entity in entities.values()
                if str(getattr(entity, "name", "")) == value
            ]
            if len(matches) == 1:
                return _Resolution(STATUS_VALID)
            if len(matches) > 1:
                return _Resolution(STATUS_INVALID, "ambiguous_entity")
        return _Resolution(STATUS_UNRESOLVED, "unknown_entity")

    def resolve_relation(self, source: str, relation_type: str, target: str) -> _Resolution:
        if not self._scope_ok():
            return self._unavailable("graph_visibility_unavailable")
        source_resolution = self.resolve_entity(source)
        if not source_resolution.valid:
            return source_resolution
        target_resolution = self.resolve_entity(target)
        if not target_resolution.valid:
            return target_resolution
        graph = self.graph
        relations = getattr(graph, "relations", None)
        if not isinstance(relations, Mapping):
            return self._unavailable("graph_relations_unavailable")
        get_entity = getattr(graph, "get_entity", None)
        entities = getattr(graph, "entities", None)

        def entity_id(value: str) -> str:
            if callable(get_entity):
                found = get_entity(value)
                if found is not None:
                    return str(getattr(found, "id", value))
            if isinstance(entities, Mapping):
                for entity in entities.values():
                    if str(getattr(entity, "name", "")) == value:
                        return str(getattr(entity, "id", value))
            return value

        source_id = entity_id(source)
        target_id = entity_id(target)
        for relation in relations.values():
            if not getattr(relation, "active", True):
                continue
            if (
                str(getattr(relation, "source", "")) == source_id
                and str(getattr(relation, "target", "")) == target_id
                and str(getattr(relation, "relation_type", "")) == relation_type
            ):
                return _Resolution(STATUS_VALID)
        return _Resolution(STATUS_UNRESOLVED, "unknown_relation")

    def resolve_evidence(self, value: str) -> _Resolution:
        if not self._scope_ok():
            return self._unavailable("graph_visibility_unavailable")
        get_evidence = getattr(self.graph, "get_evidence", None)
        if not callable(get_evidence):
            return self._unavailable("graph_evidence_unavailable")
        try:
            evidence = get_evidence(value)
        except (AttributeError, KeyError, TypeError, ValueError):
            return self._unavailable("graph_lookup_failed")
        return _Resolution(STATUS_VALID) if evidence is not None else _Resolution(
            STATUS_UNRESOLVED, "unknown_evidence"
        )


class MemoryReferenceValidator:
    """Validate only the reference fields whose semantics v1 actually defines."""

    def __init__(
        self,
        *,
        resolver: ReferenceResolver | None = None,
        fail_closed_unavailable: bool = True,
        fail_on_unsupported: bool = False,
        ontology: Any | None = None,
    ) -> None:
        self.resolver = resolver
        self.fail_closed_unavailable = bool(fail_closed_unavailable)
        self.fail_on_unsupported = bool(fail_on_unsupported)
        # Retained only so a caller can hand the project's ontology to this
        # boundary without a second constructor. It is intentionally not used as
        # an authoritative resolver in v1.
        self.ontology = ontology

    def _resolver(self, owner: str) -> ReferenceResolver | None:
        resolver = self.resolver
        if resolver is None:
            return None
        if str(getattr(resolver, "visibility", "")) != "owner":
            return None
        resolver_owner = str(getattr(resolver, "owner", ""))
        if not resolver_owner or owner_for(resolver_owner) != owner_for(owner):
            return None
        return resolver

    @staticmethod
    def _resolved(call: Callable[[], Any]) -> _Resolution:
        """Turn a resolver result into a safe resolution.

        A resolver is untrusted input at this boundary. An exception or a
        malformed return value becomes ``unavailable``; it can never become a
        false ``valid`` result, and the exception text is not copied into the
        report.
        """
        try:
            result = call()
        except Exception:
            return _Resolution(STATUS_UNAVAILABLE, "resolver_failed")
        if isinstance(result, _Resolution) and result.status in STATUSES:
            return result
        return _Resolution(STATUS_UNAVAILABLE, "invalid_resolver_result")

    def validate(
        self,
        record: MemoryRecord,
        *,
        mode: ReferenceValidationMode | str | None = None,
        owner: str = "",
        record_lookup: Callable[[str], MemoryRecord | None] | None = None,
        policy: ReferenceValidationPolicy | None = None,
        assess_unsupported: Iterable[str] = (),
    ) -> ReferenceValidationReport:
        """Inspect one proposed record. No write occurs here."""
        resolved_mode = resolve_mode(policy.mode if policy is not None and mode is None else mode)
        fail_closed = (
            policy.fail_closed_unavailable if policy is not None else self.fail_closed_unavailable
        )
        fail_on_unsupported = (
            policy.fail_on_unsupported if policy is not None else self.fail_on_unsupported
        )
        requested_unsupported = tuple(
            str(item).strip()
            for item in (
                policy.assess_unsupported if policy is not None else assess_unsupported
            )
            if str(item).strip()
        )
        if resolved_mode is ReferenceValidationMode.OFF:
            return ReferenceValidationReport(
                mode=resolved_mode,
                fail_closed_unavailable=fail_closed,
                fail_on_unsupported=fail_on_unsupported,
            )

        findings: list[ReferenceFinding] = []
        resolver = self._resolver(owner)

        for entity in record.entities:
            value = str(entity)
            findings.append(
                self._supported_finding(
                    "entities",
                    value,
                    self._resolved(partial(resolver.resolve_entity, value))
                    if resolver is not None
                    else _Resolution(STATUS_UNAVAILABLE, "graph_resolver_unavailable"),
                    owner_scope="owner_resolver",
                )
            )

        for relation in record.relations:
            if not isinstance(relation, (list, tuple)) or len(relation) != 3:
                findings.append(
                    ReferenceFinding(
                        "relations",
                        repr(relation),
                        STATUS_INVALID,
                        "malformed_relation",
                        "owner_resolver",
                    )
                )
                continue
            source, relation_type, target = (str(item) for item in relation)
            if not source.strip() or not relation_type.strip() or not target.strip():
                findings.append(
                    ReferenceFinding(
                        "relations",
                        f"{source}:{relation_type}:{target}",
                        STATUS_INVALID,
                        "missing_relation_component",
                        "owner_resolver",
                    )
                )
                continue
            findings.append(
                self._supported_finding(
                    "relations",
                    f"{source}:{relation_type}:{target}",
                    self._resolved(
                        partial(resolver.resolve_relation, source, relation_type, target)
                    )
                    if resolver is not None
                    else _Resolution(STATUS_UNAVAILABLE, "graph_resolver_unavailable"),
                    owner_scope="owner_resolver",
                )
            )

        for evidence_id in record.evidence_ids:
            value = str(evidence_id)
            if not value.strip():
                findings.append(
                    ReferenceFinding(
                        "evidence_ids", value, STATUS_INVALID, "missing_identifier", "owner_resolver"
                    )
                )
                continue
            findings.append(
                self._supported_finding(
                    "evidence_ids",
                    value,
                    self._resolved(partial(resolver.resolve_evidence, value))
                    if resolver is not None
                    else _Resolution(STATUS_UNAVAILABLE, "graph_resolver_unavailable"),
                    owner_scope="owner_resolver",
                )
            )

        for field in ("supersedes", "superseded_by"):
            value = str(getattr(record, field, "") or "")
            if not value.strip():
                continue
            if record_lookup is None:
                findings.append(
                    ReferenceFinding(
                        field, value, STATUS_UNAVAILABLE, "record_lookup_unavailable", "own"
                    )
                )
                continue
            try:
                found = record_lookup(value)
            except Exception:
                findings.append(
                    ReferenceFinding(
                        field, value, STATUS_UNAVAILABLE, "record_lookup_failed", "own"
                    )
                )
                continue
            findings.append(
                ReferenceFinding(
                    field,
                    value,
                    STATUS_VALID if found is not None else STATUS_UNRESOLVED,
                    "" if found is not None else "unknown_record",
                    "own",
                )
            )

        for field in requested_unsupported:
            if field in SUPPORTED_FIELDS:
                continue
            findings.append(
                ReferenceFinding(
                    field,
                    field,
                    STATUS_UNSUPPORTED,
                    "not_a_formal_v1_reference",
                    owner,
                )
            )

        return ReferenceValidationReport(
            mode=resolved_mode,
            findings=tuple(findings),
            fail_closed_unavailable=fail_closed,
            fail_on_unsupported=fail_on_unsupported,
        )

    @staticmethod
    def _supported_finding(
        field: str,
        value: str,
        resolution: _Resolution,
        *,
        owner_scope: str,
    ) -> ReferenceFinding:
        if not value.strip():
            return ReferenceFinding(field, value, STATUS_INVALID, "missing_identifier", owner_scope)
        return ReferenceFinding(
            field,
            value,
            resolution.status,
            resolution.reason,
            owner_scope,
        )


__all__ = [
    "MODE_LENIENT",
    "MODE_OFF",
    "MODE_STRICT",
    "OPAQUE_FIELDS",
    "STATUSES",
    "STATUS_INVALID",
    "STATUS_UNAVAILABLE",
    "STATUS_UNRESOLVED",
    "STATUS_UNSUPPORTED",
    "STATUS_VALID",
    "SUPPORTED_FIELDS",
    "GraphReferenceResolver",
    "MemoryReferenceValidationError",
    "MemoryReferenceValidator",
    "ReferenceFinding",
    "ReferenceResolver",
    "ReferenceValidationMode",
    "ReferenceValidationPolicy",
    "ReferenceValidationReport",
    "resolve_mode",
]
