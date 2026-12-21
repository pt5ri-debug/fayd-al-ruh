"""A narrow compatibility bridge between CognitiveMemory and durable memory.

The project has two memory surfaces that grew up separately:

* :class:`core.memory.CognitiveMemory` -- the original in-process working set
  used by the cognitive loop, the cycle, ontology recall, retention, and
  snapshots; and
* :class:`core.long_term_memory.LongTermMemory` -- the durable, owner-scoped
  SQLite store reached through :mod:`core.memory_api` and
  :mod:`core.memory_management`.

The controller already writes ``remember`` through the durable path, but the
legacy object it hands to the cognitive loop was a separate store: a durable
write was invisible to ``controller.memory`` and a legacy ``store`` disappeared
at process exit. :class:`DurableCognitiveMemory` closes that split without
adding a manager, registry, database, or storage layout. It is a subclass of
:class:`CognitiveMemory` whose cache is refreshed from the existing durable
store and whose writes go through that same store first.

The legacy surface is deliberately preserved for compatibility. A plain
``CognitiveMemory()`` remains an explicit in-memory-only store with exactly the
old behaviour; only a controller that already has durable memory (a
``LongTermMemory`` or a ``MemorySession``) attaches this bridge.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from core.long_term_memory import LongTermMemory
from core.memory import CognitiveMemory, MemoryItem, MemoryRecall
from core.memory_record import (
    SOURCE_SYSTEM,
    VERIFICATION_SUPERSEDED,
    MemoryKind,
    MemoryRecord,
)

#: Where the legacy item type is kept on a durable record, so an observation
#: read back after a restart is still an observation rather than a generic
#: episodic record.
LEGACY_ITEM_TYPE_KEY = "legacy_item_type"

#: A marker that the record was written by this compatibility surface.
LEGACY_MARKER_KEY = "legacy_memory"

_ITEM_TYPE_BY_KIND: dict[MemoryKind, str] = {
    MemoryKind.WORKING: "working",
    MemoryKind.EPISODIC: "episodic",
    MemoryKind.SEMANTIC: "semantic",
    MemoryKind.PROCEDURAL: "procedural",
}

_KIND_BY_ITEM_TYPE: dict[str, MemoryKind] = {
    "observation": MemoryKind.EPISODIC,
    "evidence": MemoryKind.SEMANTIC,
    "belief_state": MemoryKind.SEMANTIC,
    "episodic": MemoryKind.EPISODIC,
    "semantic": MemoryKind.SEMANTIC,
    "procedural": MemoryKind.PROCEDURAL,
    "working": MemoryKind.WORKING,
}


def _kind_for_item_type(item_type: str) -> MemoryKind:
    """Map a legacy item type onto the durable category it belongs in."""
    return _KIND_BY_ITEM_TYPE.get(item_type, MemoryKind.EPISODIC)


def _item_type_for_record(record: MemoryRecord) -> str:
    """The legacy item type a durable record came from, or its category."""
    stored = record.metadata.get(LEGACY_ITEM_TYPE_KEY)
    if isinstance(stored, str) and stored.strip():
        return stored
    return _ITEM_TYPE_BY_KIND.get(record.kind, record.kind.value)


class DurableCognitiveMemory(CognitiveMemory):
    """A :class:`CognitiveMemory` facade whose truth is the durable store.

    Reads refresh from the durable store (so a successful durable update cannot
    be hidden by a stale in-memory item), and writes are captured durably before
    the local cache is changed (so a failed durable write is never reported as a
    successful persistent write). The local cache remains because the legacy
    consumers (pattern detection, retention, ontology recall) expect
    ``MemoryItem`` objects and rich content such as ``Observation``.
    """

    def __init__(
        self,
        durable: LongTermMemory,
        *,
        local: CognitiveMemory | None = None,
        session: Any | None = None,
    ) -> None:
        super().__init__()
        self.durable = durable
        # A session is optional: when present, legacy writes go through its
        # authorization + mutation audit instead of the raw durable engine.
        self.session = session
        self._known_durable_ids: set[str] = set()
        self._syncing = False
        if local is not None:
            # Reuse the caller's cache and sub-stores, but not its writable
            # identity: every write from now on goes through ``durable``.
            self._items = dict(local._items)
            self.semantic_index = local.semantic_index
            self.working_memory = local.working_memory
            self.episodic_memory = local.episodic_memory
            self.procedural_memory = local.procedural_memory
            self.associator = local.associator
            self.consolidator = local.consolidator
            self.retriever = local.retriever
            self.decay = local.decay

    # --------------------------------------------------------------- conversion
    @staticmethod
    def _item_from_record(record: MemoryRecord) -> MemoryItem:
        return MemoryItem(
            item_id=record.record_id,
            item_type=_item_type_for_record(record),
            content=record.content,
            importance=record.importance,
            created_at=record.created_at,
            access_count=record.access_count,
            owner=record.owner,
            summary=record.summary,
            confidence=record.confidence,
            source=record.source,
            source_reference=record.source_reference,
            verification=record.verification,
            valid_from=record.valid_from,
            valid_until=record.valid_until,
            last_accessed=record.last_accessed,
            superseded_by=record.superseded_by,
            supersedes=record.supersedes,
            archived=record.archived,
            entities=record.entities,
            relations=record.relations,
            evidence_ids=record.evidence_ids,
            task_refs=record.task_refs,
            tags=record.tags,
            metadata=dict(record.metadata),
        )

    def _same_item(self, existing: MemoryItem, incoming: MemoryItem) -> bool:
        """Whether the cache already shows the durable record's fields.

        ``access_count`` is deliberately excluded: the legacy view may have
        observed an item more often than the durable row was touched, and
        ``_put_item`` keeps the larger count rather than lowering it.
        """
        return (
            existing.item_type == incoming.item_type
            and self._text_for(existing.content) == self._text_for(incoming.content)
            and existing.importance == incoming.importance
            and existing.created_at == incoming.created_at
            and existing.owner == incoming.owner
            and existing.summary == incoming.summary
            and existing.confidence == incoming.confidence
            and existing.source == incoming.source
            and existing.source_reference == incoming.source_reference
            and existing.verification == incoming.verification
            and existing.valid_from == incoming.valid_from
            and existing.valid_until == incoming.valid_until
            and existing.last_accessed == incoming.last_accessed
            and existing.superseded_by == incoming.superseded_by
            and existing.supersedes == incoming.supersedes
            and existing.archived == incoming.archived
            and existing.entities == incoming.entities
            and existing.relations == incoming.relations
            and existing.evidence_ids == incoming.evidence_ids
            and existing.task_refs == incoming.task_refs
            and existing.tags == incoming.tags
            and existing.metadata == incoming.metadata
        )

    def _capture_item(self, item: MemoryItem) -> MemoryRecord:
        """Write one legacy item through the existing durable capture path."""
        if item.owner and self.durable.owner and item.owner != self.durable.owner:
            raise ValueError(
                f"Refusing to capture an item owned by {item.owner!r} "
                f"into {self.durable.owner!r}."
            )
        existing = self.durable.get(item.item_id)
        if existing is not None:
            return existing
        text = self._text_for(item.content).strip() or item.item_type
        metadata = {**item.metadata, LEGACY_ITEM_TYPE_KEY: item.item_type, LEGACY_MARKER_KEY: True}
        common: dict[str, Any] = {
            "kind": _kind_for_item_type(item.item_type),
            "summary": item.summary,
            "source": item.source or SOURCE_SYSTEM,
            "source_reference": item.source_reference,
            "confidence": item.confidence,
            "importance": item.importance,
            "valid_from": item.valid_from,
            "valid_until": item.valid_until,
            "entities": item.entities,
            "relations": item.relations,
            "evidence_ids": item.evidence_ids,
            "task_refs": item.task_refs,
            "tags": item.tags,
            "metadata": metadata,
            "record_id": item.item_id,
            "created_at": item.created_at,
        }
        if self.session is not None:
            return self.session.remember(text, owner=item.owner or None, **common)
        return self.durable.capture(text, **common)

    def _put_item(self, item: MemoryItem) -> MemoryItem:
        """Place one item in the legacy cache, updating an existing object."""
        existing = self._items.get(item.item_id)
        if existing is None:
            self._items[item.item_id] = item
        else:
            # A rich in-process object is the better representation of the same
            # text; keep it rather than replacing it with the durable projection.
            if (
                not isinstance(existing.content, str)
                and self._text_for(existing.content) == self._text_for(item.content)
            ):
                item.content = existing.content
            existing.item_type = item.item_type
            existing.content = item.content
            existing.importance = item.importance
            existing.created_at = item.created_at
            existing.access_count = max(existing.access_count, item.access_count)
            existing.owner = item.owner
            existing.summary = item.summary
            existing.confidence = item.confidence
            existing.source = item.source
            existing.source_reference = item.source_reference
            existing.verification = item.verification
            existing.valid_from = item.valid_from
            existing.valid_until = item.valid_until
            existing.last_accessed = item.last_accessed
            existing.superseded_by = item.superseded_by
            existing.supersedes = item.supersedes
            existing.archived = item.archived
            existing.entities = item.entities
            existing.relations = item.relations
            existing.evidence_ids = item.evidence_ids
            existing.task_refs = item.task_refs
            existing.tags = item.tags
            existing.metadata = item.metadata
            item = existing
        self.semantic_index.add(item.item_id, self._text_for(item.content))
        self.working_memory.put(item.item_id, item.content, item.importance)
        if item.item_type == "observation":
            episode = self.episodic_memory.episodes.get(item.item_id)
            if episode is None:
                self.episodic_memory.store(item.item_id, item.content, item.importance)
            else:
                episode.content = item.content
                episode.importance = item.importance
                episode.created_at = item.created_at
                episode.access_count = max(episode.access_count, item.access_count)
        return item

    def _forget_local(self, item_id: str) -> None:
        self._items.pop(item_id, None)
        self.semantic_index.remove(item_id)
        self.working_memory.remove(item_id)
        self.episodic_memory.episodes.pop(item_id, None)

    # --------------------------------------------------------------- synchronisation
    def sync(self) -> None:
        """Refresh the legacy cache from the durable store's active records.

        Archived and superseded records are deliberately excluded, so a record
        archived through the durable interface disappears from the legacy read
        instead of lingering as stale state.
        """
        if self._syncing:
            return
        self._syncing = True
        try:
            active: dict[str, MemoryRecord] = {
                record.record_id: record
                for record in self.durable.all_records(include_archived=False)
                if record.verification != VERIFICATION_SUPERSEDED
            }
            # Working memory is runtime state and deliberately not in SQLite,
            # but it is still part of the same owner's memory view.
            for record in self.durable.working.items():
                if record.verification != VERIFICATION_SUPERSEDED:
                    active[record.record_id] = record
            for record in active.values():
                incoming = self._item_from_record(record)
                existing = self._items.get(record.record_id)
                if existing is None or not self._same_item(existing, incoming):
                    self._put_item(incoming)
                else:
                    existing.access_count = max(existing.access_count, incoming.access_count)
            for record_id in tuple(self._items):
                if record_id in active:
                    continue
                durable_record = self.durable.get(record_id)
                if durable_record is not None and (
                    durable_record.archived
                    or durable_record.verification == VERIFICATION_SUPERSEDED
                ):
                    self._forget_local(record_id)
                    self._known_durable_ids.discard(record_id)
            for record_id in tuple(self._known_durable_ids):
                if record_id not in active:
                    self._forget_local(record_id)
            self._known_durable_ids = set(active)
        finally:
            self._syncing = False

    def adopt(self, record: MemoryRecord) -> None:
        """Mirror one record already written through the durable API."""
        if record.owner and self.durable.owner and record.owner != self.durable.owner:
            raise ValueError(
                f"Refusing to adopt a record owned by {record.owner!r} "
                f"into {self.durable.owner!r}."
            )
        if record.archived or record.verification == VERIFICATION_SUPERSEDED:
            self._forget_local(record.record_id)
            self._known_durable_ids.discard(record.record_id)
            return
        self._put_item(self._item_from_record(record))
        self._known_durable_ids.add(record.record_id)

    def persist_local_items(self) -> int:
        """Capture pre-existing legacy-only items, returning how many were written.

        A caller that supplies its own ``CognitiveMemory`` together with durable
        memory would otherwise keep those items outside the authoritative store.
        The controller calls this once when it attaches the bridge.
        """
        written = 0
        for item in tuple(self._items.values()):
            if item.item_id in self._known_durable_ids:
                continue
            if item.archived or item.verification == VERIFICATION_SUPERSEDED:
                self._forget_local(item.item_id)
                continue
            existing = self.durable.get(item.item_id)
            if existing is not None:
                if existing.archived or existing.verification == VERIFICATION_SUPERSEDED:
                    self._forget_local(item.item_id)
                    continue
                # The durable record wins: never persist a legacy copy over it.
                self.adopt(existing)
                continue
            self._capture_item(item)
            self._known_durable_ids.add(item.item_id)
            written += 1
        return written

    # --------------------------------------------------------------- legacy API
    def store(
        self,
        item_id: str,
        item_type: str,
        content: Any,
        importance: float = 0.5,
    ) -> MemoryItem:
        """Validate, persist through the durable store, then mirror locally."""
        if not item_id.strip():
            raise ValueError("Memory item ID cannot be empty.")
        if not item_type.strip():
            raise ValueError("Memory item type cannot be empty.")
        if not 0.0 <= importance <= 1.0:
            raise ValueError("Memory importance must be between 0 and 1.")
        if item_id in self._items:
            raise ValueError(f"Memory item '{item_id}' already exists.")

        existing = self.durable.get(item_id)
        if existing is not None:
            # A durable row is still the same item after a restart; the legacy
            # duplicate rule must not depend on whether the cache was warm.
            raise ValueError(f"Memory item '{item_id}' already exists.")

        item = MemoryItem(
            item_id=item_id,
            item_type=item_type,
            content=content,
            importance=importance,
        )
        record = self._capture_item(item)
        self._known_durable_ids.add(record.record_id)
        return self._put_item(item)

    def get(self, item_id: str) -> MemoryItem | None:
        """Read the durable truth first, refreshing a stale local item."""
        record = self.durable.get(item_id)
        if record is not None:
            if record.archived or record.verification == VERIFICATION_SUPERSEDED:
                self._forget_local(item_id)
                self._known_durable_ids.discard(item_id)
                return None
            incoming = self._item_from_record(record)
            existing = self._items.get(item_id)
            if (
                existing is None
                or not self._same_item(existing, incoming)
                or existing.access_count != incoming.access_count
            ):
                item = self._put_item(incoming)
            else:
                item = existing
            self._known_durable_ids.add(item_id)
            item.access_count += 1
            return item
        local_item = self._items.get(item_id)
        if local_item is not None:
            local_item.access_count += 1
        return local_item

    def remove(self, item_id: str) -> None:
        """Archive durably (never delete), then drop the local view."""
        record = self.durable.get(item_id)
        if record is not None and not record.archived:
            if record.kind is MemoryKind.WORKING:
                self.durable.working.remove(item_id)
            elif self.session is not None:
                report = self.session.archive(item_id)
                if not getattr(report, "ok", False):
                    raise RuntimeError(f"Could not archive durable memory {item_id!r}.")
            elif not self.durable.archive(item_id):
                raise RuntimeError(f"Could not archive durable memory {item_id!r}.")
        self._forget_local(item_id)
        self._known_durable_ids.discard(item_id)

    def find_by_type(self, item_type: str) -> list[MemoryItem]:
        self.sync()
        return super().find_by_type(item_type)

    def important_items(self, minimum_importance: float = 0.5) -> list[MemoryItem]:
        self.sync()
        return super().important_items(minimum_importance)

    def recall(
        self,
        query: str,
        *,
        item_types: Iterable[str] | None = None,
        limit: int = 5,
        minimum_relevance: float = 0.0,
    ) -> list[MemoryRecall]:
        self.sync()
        return super().recall(
            query,
            item_types=item_types,
            limit=limit,
            minimum_relevance=minimum_relevance,
        )

    def recall_episodes(self, query: str, limit: int = 5):
        self.sync()
        return super().recall_episodes(query, limit=limit)

    def apply_decay(self, rate: float = 0.01):
        """Decay the durable episodic rows first, then refresh the local view.

        The legacy method only changed its in-process ``Episode`` objects, so a
        subsequent ``sync`` silently restored the old importance. Persisting the
        decayed importance keeps the bridge and the durable store in step.
        """
        self.sync()
        if self.session is not None:
            updated = self.session.apply_decay(rate)
        else:
            updated = self.durable.apply_decay(rate)
        self.sync()
        return [record.importance for record in updated]

    def apply_retention(self, policy):
        self.sync()
        return super().apply_retention(policy)

    def clear(self) -> None:
        """Archive every active durable record, then clear the local cache.

        The durable store's own contract is archive-not-delete, so ``clear``
        cannot become a silent destructive delete of persistent memory.
        """
        for record in tuple(self.durable.all_records(include_archived=False)):
            self.remove(record.record_id)
        self.durable.working.clear()
        for item_id in tuple(self._items):
            self._forget_local(item_id)
        self._known_durable_ids.clear()

    @property
    def size(self) -> int:
        self.sync()
        return len(self._items)

    def items(self) -> tuple[MemoryItem, ...]:
        """A snapshot of the legacy view after refreshing from durable."""
        self.sync()
        return tuple(self._items.values())


__all__ = [
    "LEGACY_ITEM_TYPE_KEY",
    "LEGACY_MARKER_KEY",
    "DurableCognitiveMemory",
]
