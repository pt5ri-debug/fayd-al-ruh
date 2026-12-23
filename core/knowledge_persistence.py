"""Durable, transactional persistence for a knowledge graph.

The graph (:mod:`core.knowledge_graph`) lives in memory. The project already
persists a *whole cognitive snapshot* through :mod:`core.knowledge_store`, but a
snapshot is an all-or-nothing document: it cannot save one entity, and a single
bad record makes the whole file unreadable. This module is the smaller, more
robust counterpart the task asks for -- **efficient local storage** of entities,
relations, evidence, and beliefs with **history**, over the project's own
:class:`~storage.sqlite_store.SqliteStore` (SQLite from the standard library) and
its :class:`~storage.json_store.JsonStore` fallback.

Three properties matter and are all enforced here:

* **atomic** -- a save builds and validates the complete payload first, writes
  every new record into an isolated generation, and publishes that generation by
  writing one ``meta`` document last. A failed save leaves the previous committed
  generation untouched, so a reader sees either the previous complete snapshot or
  the new complete one, never a mixed intermediate state.
* **corruption-tolerant** -- a legacy record that will not parse is **skipped and
  counted**, never fatal; ``LoadReport.skipped`` says how many and why, so a
  damaged legacy store degrades to "most of the knowledge" rather than "no
  session". A malformed Belief, a broken reference from valid records, or an
  unsupported schema is rejected before the destination graph is changed.
* **faithful** -- a round trip preserves ids, types, timestamps, confidence,
  evidence links, belief state, and the entity/relation history this Phase adds,
  so ``load(save(g))`` is the same graph.

Schema compatibility is explicit. The legacy format is **1** (entities,
relations, and evidence only). The current format is **2**; it adds the
``kg_beliefs`` namespace and a generation map in the meta document. A newer major
schema is refused before any destination graph is touched; a schema-1 snapshot is
readable through the same read-only load path and is never rewritten.

Local-only. SQLite is unsupported on a network drive, so this is documented as a
local store; it never reaches the network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock, RLock
from typing import Any
from uuid import uuid4

from core.belief import Belief, BeliefStatus
from core.entity import Entity, EntityType
from core.evidence import Evidence
from core.knowledge_graph import KnowledgeGraph
from core.relation import Relation

#: The namespace inside the store that holds one graph's records.
NAMESPACE_ENTITIES = "kg_entities"
NAMESPACE_RELATIONS = "kg_relations"
NAMESPACE_EVIDENCE = "kg_evidence"
NAMESPACE_BELIEFS = "kg_beliefs"
NAMESPACE_META = "kg_meta"

#: The schema version written by this build. Version 1 is the legacy format
#: (no beliefs and no generation map); version 2 adds beliefs and generation
#: publication.
LEGACY_SCHEMA_VERSION = 1
SCHEMA_VERSION = 2

#: The meta key. It is written **last**, so its presence means the save finished.
META_KEY = "graph"

_BASE_NAMESPACES: dict[str, str] = {
    NAMESPACE_ENTITIES: NAMESPACE_ENTITIES,
    NAMESPACE_RELATIONS: NAMESPACE_RELATIONS,
    NAMESPACE_EVIDENCE: NAMESPACE_EVIDENCE,
    NAMESPACE_BELIEFS: NAMESPACE_BELIEFS,
}

_STORE_LOCKS: dict[str, Any] = {}
_STORE_LOCKS_GUARD = Lock()


class PersistenceError(ValueError):
    """A stored graph cannot be safely read or written."""


class SchemaVersionError(PersistenceError):
    """The stored graph declares a schema this build cannot read."""


class SnapshotValidationError(PersistenceError):
    """A stored graph contains malformed records or broken references."""


@dataclass(frozen=True)
class SaveReport:
    """What a save wrote."""

    path: str
    entities: int
    relations: int
    evidence: int
    beliefs: int = 0
    schema_version: int = SCHEMA_VERSION

    def describe(self) -> str:
        return (
            f"saved {self.entities} entity/entities, {self.relations} relation(s), "
            f"{self.evidence} evidence item(s), {self.beliefs} belief(s) to {self.path}"
        )


@dataclass(frozen=True)
class LoadReport:
    """What a load read, and what it could not."""

    path: str
    entities: int = 0
    relations: int = 0
    evidence: int = 0
    beliefs: int = 0
    skipped: int = 0
    reasons: tuple[str, ...] = field(default=())
    schema_version: int = 0

    @property
    def ok(self) -> bool:
        return self.schema_version > 0

    def describe(self) -> str:
        text = (
            f"loaded {self.entities} entity/entities, {self.relations} relation(s), "
            f"{self.evidence} evidence item(s), {self.beliefs} belief(s) from {self.path}"
        )
        if self.skipped:
            text += f"; skipped {self.skipped} unreadable record(s)"
        if not self.ok:
            text = f"no stored graph at {self.path}"
        return text


def _store_lock(store: Any) -> Any:
    """The process-wide lock for one physical store.

    ``KnowledgePersistence`` instances are cheap and callers create them per
    operation, so a lock held on one instance would not serialize two writers of
    the same SQLite/JSON store. The key is the store's own resolved location;
    an in-memory fake without a location is keyed by its identity.
    """
    location = getattr(store, "path", None) or getattr(store, "root", None) or id(store)
    key = f"{type(store).__module__}.{type(store).__qualname__}:{location}"
    with _STORE_LOCKS_GUARD:
        return _STORE_LOCKS.setdefault(key, RLock())


class KnowledgePersistence:
    """Save and load a graph through a store (SQLite by default, JSON fallback).

    ``store`` is any object with ``save``/``load``/``list_keys``/``delete`` --
    :class:`~storage.sqlite_store.SqliteStore` and
    :class:`~storage.json_store.JsonStore` both qualify, so a caller chooses the
    backend without this module knowing which.
    """

    def __init__(self, store: Any, *, name: str = "graph") -> None:
        self.store = store
        self.name = name
        self._lock = _store_lock(store)

    # -- save --------------------------------------------------------------

    def save(
        self,
        graph: KnowledgeGraph,
        *,
        versions: dict[str, list[Any]] | None = None,
    ) -> SaveReport:
        """Persist the graph atomically.

        The complete payload is serialized and validated before any write. The
        first save uses the legacy base namespaces so an existing legacy file is
        readable; later saves write a fresh generation and publish it through the
        meta marker. A failed write removes only the new generation and leaves
        the previously committed one untouched.
        """
        with self._lock:
            existing = self.store.load(NAMESPACE_META, META_KEY)
            if existing is not None:
                schema = self._schema_of(existing)
                if schema > SCHEMA_VERSION:
                    raise SchemaVersionError(
                        f"Stored graph schema {schema} is newer than supported {SCHEMA_VERSION}."
                    )
                current = self._namespaces_of(existing)
                retired = self._retired_of(existing)
            else:
                current = dict(_BASE_NAMESPACES)
                retired = []

            primitives = _serialize_graph(graph)
            _validate_staged(primitives)

            first_save = existing is None
            if first_save:
                write_namespaces = dict(_BASE_NAMESPACES)
            else:
                write_namespaces = _generation_namespaces(uuid4().hex)

            meta = {
                "schema_version": SCHEMA_VERSION,
                "name": self.name,
                "saved_at": datetime.now(UTC).isoformat(),
                "entities": len(graph.entities),
                "relations": len(graph.relations),
                "evidence": len(graph.evidence),
                "beliefs": len(graph.beliefs),
                "versions": versions or {},
                "record_namespaces": write_namespaces,
                "retired_namespaces": [] if first_save else list(retired) + [current],
            }
            try:
                for namespace, records in primitives.items():
                    target_namespace = write_namespaces[namespace]
                    for key, value in records.items():
                        self.store.save(target_namespace, key, value)
                # The marker last: if anything before this line fails, the old
                # meta still points at the old, complete generation.
                self.store.save(NAMESPACE_META, META_KEY, meta)
            except Exception:
                # The new generation is not referenced by the committed meta (or
                # there was no committed meta), so removing it cannot destroy a
                # previously valid snapshot.
                self._remove_namespaces(write_namespaces)
                raise

            return SaveReport(
                path=self._path(),
                entities=len(graph.entities),
                relations=len(graph.relations),
                evidence=len(graph.evidence),
                beliefs=len(graph.beliefs),
                schema_version=SCHEMA_VERSION,
            )

    # -- load --------------------------------------------------------------

    def load(
        self,
        graph: KnowledgeGraph | None = None,
        *,
        strict: bool = False,
    ) -> tuple[KnowledgeGraph, LoadReport]:
        """Read a stored graph without exposing a partial reconstruction.

        Legacy corruption tolerance is preserved: an unreadable entity/evidence/
        relation record is skipped and counted, and a relation that depended on
        one of those unreadable records is skipped with it. A malformed Belief, a
        broken reference from otherwise valid records, or an unsupported schema is
        rejected before the destination graph is changed.

        ``strict=True`` turns every skipped record into a rejection. The default
        remains the documented legacy tolerance.
        """
        with self._lock:
            meta = self.store.load(NAMESPACE_META, META_KEY)
            if meta is None:
                target = graph if graph is not None else KnowledgeGraph()
                return target, LoadReport(path=self._path())
            schema = self._schema_of(meta)
            namespaces = self._namespaces_of(meta)
            raw, read_errors = self._read_records(namespaces)
            staging, skipped, reasons = self._restore_records(
                raw, read_errors, strict=strict
            )

            if graph is None:
                target = staging
            else:
                target = self._publish_into(graph, staging)
            return target, LoadReport(
                path=self._path(),
                entities=len(target.entities),
                relations=len(target.relations),
                evidence=len(target.evidence),
                beliefs=len(target.beliefs),
                skipped=skipped,
                reasons=tuple(reasons),
                schema_version=schema,
            )

    def load_legacy(self, graph: KnowledgeGraph | None = None) -> tuple[KnowledgeGraph, LoadReport]:
        """Read a legacy (schema-1) or current snapshot through the read-only path.

        The source is never rewritten. This is the explicit compatibility door
        for a caller that wants to import an old graph into a new one.
        """
        return self.load(graph)

    def import_legacy(self, graph: KnowledgeGraph | None = None) -> tuple[KnowledgeGraph, LoadReport]:
        """Alias for :meth:`load_legacy`, kept explicit for callers/docs."""
        return self.load_legacy(graph)

    def versions(self) -> dict[str, Any]:
        """The stored history mapping (entity/relation versions), or an empty dict."""
        with self._lock:
            meta = self.store.load(NAMESPACE_META, META_KEY)
            if isinstance(meta, dict):
                stored = meta.get("versions")
                if isinstance(stored, dict):
                    return stored
            return {}

    def clear(self) -> None:
        """Remove every stored record for this graph (a confirmed reset)."""
        with self._lock:
            meta = self.store.load(NAMESPACE_META, META_KEY)
            namespaces: list[dict[str, str]] = []
            if isinstance(meta, dict):
                namespaces.append(self._namespaces_of(meta))
                namespaces.extend(self._retired_of(meta))
            namespaces.append(dict(_BASE_NAMESPACES))
            for names in namespaces:
                self._remove_namespaces(names)
            self.store.delete(NAMESPACE_META, META_KEY)

    def exists(self) -> bool:
        """Whether a completed, schema-declaring save is present."""
        with self._lock:
            meta = self.store.load(NAMESPACE_META, META_KEY)
            if not isinstance(meta, dict):
                return False
            raw = meta.get("schema_version")
            return isinstance(raw, int) and not isinstance(raw, bool) and raw >= 1

    def _path(self) -> str:
        path = getattr(self.store, "path", None) or getattr(self.store, "root", None)
        return str(path) if path is not None else repr(self.store)

    # -- schema / generation helpers ---------------------------------------

    @staticmethod
    def _schema_of(meta: Any) -> int:
        if not isinstance(meta, dict):
            raise SchemaVersionError("Stored graph metadata is not an object.")
        raw = meta.get("schema_version")
        if not isinstance(raw, int) or isinstance(raw, bool):
            raise SchemaVersionError("Stored graph has no unambiguous schema version.")
        if raw < 1:
            raise SchemaVersionError(f"Invalid stored graph schema version: {raw}.")
        if raw > SCHEMA_VERSION:
            raise SchemaVersionError(
                f"Stored graph schema {raw} is newer than supported {SCHEMA_VERSION}."
            )
        return raw

    @staticmethod
    def _namespaces_of(meta: dict[str, Any]) -> dict[str, str]:
        stored = meta.get("record_namespaces")
        if stored is None:
            return dict(_BASE_NAMESPACES)
        if not isinstance(stored, dict):
            raise SchemaVersionError("Stored graph namespace map is malformed.")
        resolved: dict[str, str] = {}
        for kind in _BASE_NAMESPACES:
            value = stored.get(kind)
            if not isinstance(value, str) or not value:
                raise SchemaVersionError(f"Stored graph namespace {kind!r} is malformed.")
            resolved[kind] = value
        return resolved

    @staticmethod
    def _retired_of(meta: dict[str, Any]) -> list[dict[str, str]]:
        stored = meta.get("retired_namespaces", [])
        if not isinstance(stored, list):
            raise SchemaVersionError("Stored graph retired-namespace map is malformed.")
        retired: list[dict[str, str]] = []
        for item in stored:
            if not isinstance(item, dict):
                raise SchemaVersionError("Stored graph retired namespace is malformed.")
            resolved: dict[str, str] = {}
            for kind in _BASE_NAMESPACES:
                value = item.get(kind)
                if not isinstance(value, str) or not value:
                    raise SchemaVersionError("Stored graph retired namespace is malformed.")
                resolved[kind] = value
            retired.append(resolved)
        return retired

    def _read_records(
        self, namespaces: dict[str, str]
    ) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, str]]]:
        raw: dict[str, dict[str, Any]] = {kind: {} for kind in _BASE_NAMESPACES}
        errors: dict[str, dict[str, str]] = {kind: {} for kind in _BASE_NAMESPACES}
        for kind, namespace in namespaces.items():
            for key in self.store.list_keys(namespace):
                try:
                    raw[kind][key] = self.store.load(namespace, key)
                except Exception as error:
                    errors[kind][key] = type(error).__name__
        return raw, errors

    def _restore_records(
        self,
        raw: dict[str, dict[str, Any]],
        read_errors: dict[str, dict[str, str]],
        *,
        strict: bool,
    ) -> tuple[KnowledgeGraph, int, list[str]]:
        skipped = 0
        reasons: list[str] = []
        parse_errors: dict[str, dict[str, str]] = {
            kind: dict(read_errors.get(kind, {})) for kind in _BASE_NAMESPACES
        }

        if read_errors.get(NAMESPACE_BELIEFS):
            key = sorted(read_errors[NAMESPACE_BELIEFS])[0]
            raise SnapshotValidationError(f"Unreadable belief record {key!r}.")

        parsed: dict[str, dict[str, Any]] = {kind: {} for kind in _BASE_NAMESPACES}
        parsers = {
            NAMESPACE_EVIDENCE: _evidence_from_primitive,
            NAMESPACE_ENTITIES: _entity_from_primitive,
            NAMESPACE_BELIEFS: _belief_from_primitive,
            NAMESPACE_RELATIONS: _relation_from_primitive,
        }
        for kind, parser in parsers.items():
            for key, value in raw[kind].items():
                try:
                    item = parser(value)
                    if getattr(item, "id", None) != key:
                        raise ValueError("record id does not match its key")
                    parsed[kind][key] = item
                except Exception as error:
                    if kind == NAMESPACE_BELIEFS:
                        raise SnapshotValidationError(
                            f"Malformed belief record {key!r}: {type(error).__name__}: {error}"
                        ) from error
                    parse_errors[kind][key] = type(error).__name__
                    reasons.append(f"{_kind_name(kind)} {key}: {type(error).__name__}")
                    skipped += 1

        if strict:
            for kind in (NAMESPACE_EVIDENCE, NAMESPACE_ENTITIES, NAMESPACE_RELATIONS):
                if parse_errors[kind]:
                    raise SnapshotValidationError(
                        f"Malformed {_kind_name(kind)} record(s): "
                        + ", ".join(sorted(parse_errors[kind]))
                    )

        staging = KnowledgeGraph()
        for key, evidence in parsed[NAMESPACE_EVIDENCE].items():
            try:
                staging.add_evidence(evidence)
            except Exception as error:
                if strict:
                    raise SnapshotValidationError(f"Invalid evidence {key}: {error}") from error
                parse_errors[NAMESPACE_EVIDENCE][key] = type(error).__name__
                reasons.append(f"evidence {key}: {type(error).__name__}")
                skipped += 1

        for key, entity in parsed[NAMESPACE_ENTITIES].items():
            try:
                staging.add_entity(entity)
            except Exception as error:
                if strict:
                    raise SnapshotValidationError(f"Invalid entity {key}: {error}") from error
                parse_errors[NAMESPACE_ENTITIES][key] = type(error).__name__
                reasons.append(f"entity {key}: {type(error).__name__}")
                skipped += 1

        for key, belief in parsed[NAMESPACE_BELIEFS].items():
            try:
                staging.add_belief(belief)
            except Exception as error:
                raise SnapshotValidationError(f"Invalid belief {key}: {error}") from error

        for key, relation in parsed[NAMESPACE_RELATIONS].items():
            missing = [
                endpoint
                for endpoint in (relation.source, relation.target)
                if endpoint not in staging.entities
            ]
            if missing:
                if all(item in parse_errors[NAMESPACE_ENTITIES] for item in missing):
                    reasons.append(f"relation {key}: unreadable endpoint")
                    skipped += 1
                    continue
                raise SnapshotValidationError(
                    f"Relation {key} references missing entity {missing[0]}."
                )
            if relation.belief_id is not None and relation.belief_id not in staging.beliefs:
                raise SnapshotValidationError(
                    f"Relation {key} references missing belief {relation.belief_id}."
                )
            missing_evidence = [
                item for item in relation.evidence_ids if item not in staging.evidence
            ]
            if missing_evidence:
                if all(
                    item in parse_errors[NAMESPACE_EVIDENCE] for item in missing_evidence
                ):
                    reasons.append(f"relation {key}: unreadable evidence")
                    skipped += 1
                    continue
                raise SnapshotValidationError(
                    f"Relation {key} references missing evidence {missing_evidence[0]}."
                )
            try:
                staging.add_relation(relation)
            except Exception as error:
                raise SnapshotValidationError(f"Invalid relation {key}: {error}") from error

        errors = staging.validate()
        if errors:
            raise SnapshotValidationError(
                "Restored graph is inconsistent: " + "; ".join(errors)
            )
        return staging, skipped, reasons

    @staticmethod
    def _publish_into(target: KnowledgeGraph, staging: KnowledgeGraph) -> KnowledgeGraph:
        """Merge a validated staging graph into ``target`` in one locked swap."""
        combined = KnowledgeGraph()
        for namespace in ("evidence", "entities", "beliefs", "relations"):
            destination = getattr(combined, namespace)
            for key, item in getattr(target, namespace).items():
                if key in destination:
                    raise SnapshotValidationError(f"Duplicate {namespace} id {key}.")
                destination[key] = item
        for namespace in ("evidence", "entities", "beliefs", "relations"):
            destination = getattr(combined, namespace)
            for key, item in getattr(staging, namespace).items():
                if key in destination:
                    raise SnapshotValidationError(f"Duplicate {namespace} id {key}.")
                destination[key] = item
        errors = combined.validate()
        if errors:
            raise SnapshotValidationError("Combined graph is inconsistent: " + "; ".join(errors))
        with target.transaction():
            target.evidence.clear()
            target.evidence.update(combined.evidence)
            target.entities.clear()
            target.entities.update(combined.entities)
            target.beliefs.clear()
            target.beliefs.update(combined.beliefs)
            target.relations.clear()
            target.relations.update(combined.relations)
        return target

    def _remove_namespaces(self, namespaces: dict[str, str]) -> None:
        for namespace in namespaces.values():
            try:
                for key in self.store.list_keys(namespace):
                    self.store.delete(namespace, key)
            except Exception:
                # Cleanup is best-effort; the committed meta never points at a
                # namespace this method is removing.
                continue


def _generation_namespaces(generation: str) -> dict[str, str]:
    return {kind: f"{base}__{generation}" for kind, base in _BASE_NAMESPACES.items()}


def _kind_name(namespace: str) -> str:
    return {
        NAMESPACE_ENTITIES: "entity",
        NAMESPACE_RELATIONS: "relation",
        NAMESPACE_EVIDENCE: "evidence",
        NAMESPACE_BELIEFS: "belief",
    }.get(namespace, namespace)


def _serialize_graph(graph: KnowledgeGraph) -> dict[str, dict[str, dict[str, Any]]]:
    return {
        NAMESPACE_ENTITIES: {
            entity.id: _entity_to_primitive(entity) for entity in graph.entities.values()
        },
        NAMESPACE_RELATIONS: {
            relation.id: _relation_to_primitive(relation)
            for relation in graph.relations.values()
        },
        NAMESPACE_EVIDENCE: {
            evidence.id: _evidence_to_primitive(evidence)
            for evidence in graph.evidence.values()
        },
        NAMESPACE_BELIEFS: {
            belief.id: _belief_to_primitive(belief) for belief in graph.beliefs.values()
        },
    }


def _validate_staged(primitives: dict[str, dict[str, dict[str, Any]]]) -> None:
    """Prove the payload can be read back before the committed save is replaced."""
    restored = KnowledgeGraph()
    for item in primitives[NAMESPACE_EVIDENCE].values():
        restored.add_evidence(_evidence_from_primitive(item))
    for item in primitives[NAMESPACE_ENTITIES].values():
        restored.add_entity(_entity_from_primitive(item))
    for item in primitives[NAMESPACE_BELIEFS].values():
        restored.add_belief(_belief_from_primitive(item))
    for item in primitives[NAMESPACE_RELATIONS].values():
        restored.add_relation(_relation_from_primitive(item))
    errors = restored.validate()
    if errors:
        raise SnapshotValidationError("Graph cannot be persisted: " + "; ".join(errors))


# -- primitives -----------------------------------------------------------


def _entity_to_primitive(entity: Entity) -> dict[str, Any]:
    return {
        "id": entity.id,
        "entity_type": entity.entity_type.value,
        "name": entity.name,
        "properties": dict(entity.properties),
        "relations": list(entity.relations),
        "confidence": entity.confidence,
        "activation": entity.activation,
        "metadata": dict(entity.metadata),
        "created_at": entity.created_at.isoformat(),
        "updated_at": entity.updated_at.isoformat(),
    }


def _entity_from_primitive(data: Any) -> Entity:
    if not isinstance(data, dict):
        raise ValueError("entity record is not a mapping")
    entity = Entity(
        entity_type=EntityType(data["entity_type"]),
        name=data["name"],
        id=data["id"],
        properties=dict(data.get("properties", {})),
        relations=list(data.get("relations", [])),
        confidence=float(data.get("confidence", 1.0)),
        activation=float(data.get("activation", 0.0)),
        metadata=dict(data.get("metadata", {})),
    )
    if data.get("created_at"):
        entity.created_at = datetime.fromisoformat(data["created_at"])
    if data.get("updated_at"):
        entity.updated_at = datetime.fromisoformat(data["updated_at"])
    return entity


def _relation_to_primitive(relation: Relation) -> dict[str, Any]:
    return {
        "id": relation.id,
        "source": relation.source,
        "target": relation.target,
        "relation_type": relation.relation_type,
        "confidence": relation.confidence,
        "belief_id": relation.belief_id,
        "evidence_ids": list(relation.evidence_ids),
        "metadata": dict(relation.metadata),
        "created_at": relation.created_at.isoformat(),
        "updated_at": relation.updated_at.isoformat(),
        "active": relation.active,
    }


def _relation_from_primitive(data: Any) -> Relation:
    if not isinstance(data, dict):
        raise ValueError("relation record is not a mapping")
    relation = Relation(
        source=data["source"],
        target=data["target"],
        relation_type=data["relation_type"],
        confidence=float(data.get("confidence", 0.5)),
        belief_id=data.get("belief_id"),
        evidence_ids=list(data.get("evidence_ids", [])),
        metadata=dict(data.get("metadata", {})),
        id=data["id"],
        active=bool(data.get("active", True)),
    )
    if data.get("created_at"):
        relation.created_at = datetime.fromisoformat(data["created_at"])
    if data.get("updated_at"):
        relation.updated_at = datetime.fromisoformat(data["updated_at"])
    return relation


def _evidence_to_primitive(evidence: Evidence) -> dict[str, Any]:
    return {
        "id": evidence.id,
        "description": evidence.description,
        "source": evidence.source,
        "supports": evidence.supports,
        "strength": evidence.strength,
        "data": dict(evidence.data),
        "created_at": evidence.created_at.isoformat(),
    }


def _evidence_from_primitive(data: Any) -> Evidence:
    if not isinstance(data, dict):
        raise ValueError("evidence record is not a mapping")
    evidence = Evidence(
        description=data["description"],
        source=data["source"],
        supports=bool(data.get("supports", True)),
        strength=float(data.get("strength", 1.0)),
        data=dict(data.get("data", {})),
        id=data["id"],
    )
    if data.get("created_at"):
        evidence.created_at = datetime.fromisoformat(data["created_at"])
    return evidence


def _belief_to_primitive(belief: Belief) -> dict[str, Any]:
    return {
        "id": belief.id,
        "statement": belief.statement,
        "confidence": belief.confidence,
        "status": belief.status.value,
        "source_hypothesis_id": belief.source_hypothesis_id,
        "supporting_evidence": list(belief.supporting_evidence),
        "contradicting_evidence": list(belief.contradicting_evidence),
        "metadata": dict(belief.metadata),
        "created_at": belief.created_at.isoformat(),
        "updated_at": belief.updated_at.isoformat(),
    }


def _belief_from_primitive(data: Any) -> Belief:
    if not isinstance(data, dict):
        raise ValueError("belief record is not a mapping")
    if not isinstance(data.get("id"), str) or not data["id"].strip():
        raise ValueError("belief id is missing")
    if not isinstance(data.get("statement"), str):
        raise ValueError("belief statement is missing")
    if "confidence" not in data:
        raise ValueError("belief confidence is missing")
    if "status" not in data:
        raise ValueError("belief status is missing")
    supporting = data.get("supporting_evidence", [])
    contradicting = data.get("contradicting_evidence", [])
    metadata = data.get("metadata", {})
    if not isinstance(supporting, (list, tuple)):
        raise ValueError("belief supporting evidence is not a list")
    if not isinstance(contradicting, (list, tuple)):
        raise ValueError("belief contradicting evidence is not a list")
    if not isinstance(metadata, dict):
        raise ValueError("belief metadata is not an object")
    belief = Belief(
        statement=data["statement"],
        confidence=float(data["confidence"]),
        status=BeliefStatus(data["status"]),
        source_hypothesis_id=data.get("source_hypothesis_id"),
        id=data["id"],
        supporting_evidence=list(supporting),
        contradicting_evidence=list(contradicting),
        metadata=dict(metadata),
    )
    if data.get("created_at"):
        belief.created_at = datetime.fromisoformat(data["created_at"])
    if data.get("updated_at"):
        belief.updated_at = datetime.fromisoformat(data["updated_at"])
    return belief


__all__ = [
    "LEGACY_SCHEMA_VERSION",
    "META_KEY",
    "NAMESPACE_BELIEFS",
    "NAMESPACE_ENTITIES",
    "NAMESPACE_EVIDENCE",
    "NAMESPACE_META",
    "NAMESPACE_RELATIONS",
    "PersistenceError",
    "SCHEMA_VERSION",
    "KnowledgePersistence",
    "LoadReport",
    "SaveReport",
    "SchemaVersionError",
    "SnapshotValidationError",
]
