from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from core.episodic_memory import EpisodicMemory
from core.memory_associator import MemoryAssociator
from core.memory_consolidator import MemoryConsolidator
from core.memory_decay import MemoryDecay
from core.memory_retriever import MemoryRetriever
from core.procedural_memory import ProceduralMemory
from core.semantic_memory import SemanticMemoryIndex
from core.working_memory import WorkingMemory


@dataclass
class MemoryItem:
    """A single item stored in cognitive memory.

    ``content`` is intentionally rich in-process (an ``Observation`` or an
    ``Evidence`` object). The durable text field can only carry the item's
    textual projection -- ``content.content`` when the object has one, else
    ``str(content)`` -- so after a restart the item is text, not the original
    object. That is the documented boundary; the durable record still holds the
    provenance and lifecycle fields mirrored below.
    """

    item_id: str

    item_type: str

    content: Any

    importance: float = 0.5

    created_at: datetime = field(
        default_factory=lambda: datetime.now(UTC)
    )

    access_count: int = 0

    # The durable record fields the compatibility view can carry. A plain
    # CognitiveMemory leaves them at their defaults; DurableCognitiveMemory
    # mirrors the durable truth into them so a round trip does not silently
    # drop provenance, confidence, status, or lifecycle metadata.
    owner: str = ""
    summary: str = ""
    confidence: float = 0.5
    source: str = "system"
    source_reference: str = ""
    verification: str = "unverified"
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    last_accessed: datetime | None = None
    superseded_by: str = ""
    supersedes: str = ""
    archived: bool = False
    entities: tuple[str, ...] = ()
    relations: tuple[tuple[str, str, str], ...] = ()
    evidence_ids: tuple[str, ...] = ()
    task_refs: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MemoryRecall:
    """A memory selected for the current working context."""

    item: MemoryItem
    relevance: float
    activation: float
    semantic_similarity: float = 0.0
    linked_relation: tuple[str, str, str] | None = None
    """Ontology relation that made the item reachable, as (source_id, type, target_id)."""


class CognitiveMemory:
    """
    Basic cognitive memory.

    Stores observations, evidence, beliefs,
    and other cognitive objects by ID.
    """

    def __init__(self) -> None:
        self._items: dict[str, MemoryItem] = {}
        self.semantic_index = SemanticMemoryIndex()
        self.working_memory = WorkingMemory()
        self.episodic_memory = EpisodicMemory()
        self.procedural_memory = ProceduralMemory()
        self.associator = MemoryAssociator()
        self.consolidator = MemoryConsolidator()
        self.retriever = MemoryRetriever()
        self.decay = MemoryDecay()

    def store(
        self,
        item_id: str,
        item_type: str,
        content: Any,
        importance: float = 0.5,
    ) -> MemoryItem:

        if not item_id.strip():
            raise ValueError(
                "Memory item ID cannot be empty."
            )

        if not item_type.strip():
            raise ValueError(
                "Memory item type cannot be empty."
            )

        if not 0.0 <= importance <= 1.0:
            raise ValueError(
                "Memory importance must be between 0 and 1."
            )

        if item_id in self._items:
            raise ValueError(
                f"Memory item '{item_id}' already exists."
            )

        item = MemoryItem(
            item_id=item_id,
            item_type=item_type,
            content=content,
            importance=importance,
        )

        self._items[item_id] = item
        self.semantic_index.add(item_id, self._text_for(content))
        self.working_memory.put(item_id, content, importance)
        if item_type == "observation":
            self.episodic_memory.store(item_id, content, importance)

        return item

    def get(
        self,
        item_id: str,
    ) -> MemoryItem | None:

        item = self._items.get(item_id)

        if item is not None:
            item.access_count += 1

        return item

    def remove(self, item_id: str) -> None:
        self._items.pop(item_id, None)
        self.semantic_index.remove(item_id)
        self.working_memory.remove(item_id)
        self.episodic_memory.episodes.pop(item_id, None)

    def find_by_type(
        self,
        item_type: str,
    ) -> list[MemoryItem]:

        return [
            item
            for item in self._items.values()
            if item.item_type == item_type
        ]

    def important_items(
        self,
        minimum_importance: float = 0.5,
    ) -> list[MemoryItem]:

        return [
            item
            for item in self._items.values()
            if item.importance >= minimum_importance
        ]

    def recall(
        self,
        query: str,
        *,
        item_types: Iterable[str] | None = None,
        limit: int = 5,
        minimum_relevance: float = 0.0,
    ) -> list[MemoryRecall]:
        """Retrieve a small, ranked working-memory context.

        Ranking combines lexical relevance, stored importance, and previous
        use.  It is deliberately deterministic and dependency-free, so it can
        later be replaced by embedding/vector retrieval without changing the
        controller API.
        """

        if not query.strip():
            raise ValueError("Recall query cannot be empty.")

        if limit < 1:
            raise ValueError("Recall limit must be at least 1.")

        if not 0.0 <= minimum_relevance <= 1.0:
            raise ValueError(
                "Minimum relevance must be between 0 and 1."
            )

        allowed_types = set(item_types) if item_types is not None else None
        query_tokens = self._tokens(query)
        semantic_scores = {
            match.item_id: max(0.0, match.score)
            for match in self.semantic_index.search(query, limit=max(limit * 4, self.size))
        }
        recalls: list[MemoryRecall] = []

        for item in self._items.values():
            if allowed_types is not None and item.item_type not in allowed_types:
                continue

            lexical_relevance = self._similarity(
                query_tokens,
                self._tokens(self._text_for(item.content)),
            )
            semantic_similarity = semantic_scores.get(item.item_id, 0.0)
            relevance = max(lexical_relevance, semantic_similarity)

            if relevance < minimum_relevance:
                continue

            familiarity = min(item.access_count, 5) / 5
            activation = round(
                0.7 * relevance + 0.2 * item.importance + 0.1 * familiarity,
                6,
            )
            recalls.append(
                MemoryRecall(
                    item=item,
                    relevance=round(relevance, 6),
                    activation=activation,
                    semantic_similarity=round(semantic_similarity, 6),
                )
            )

        recalls.sort(
            key=lambda recall: (
                -recall.activation,
                -recall.relevance,
                recall.item.item_id,
            )
        )
        selected = recalls[:limit]

        for recall in selected:
            recall.item.access_count += 1

        return selected

    def recall_episodes(self, query: str, limit: int = 5):
        """Retrieve episodic experiences through the semantic retriever."""
        return self.retriever.retrieve(
            query,
            self.episodic_memory,
            self.semantic_index,
            self.associator,
            limit=limit,
        )

    def apply_decay(self, rate: float = .01):
        """Apply the forgetting curve to every stored episode."""
        return [self.decay.apply(episode, rate) for episode in self.episodic_memory.episodes.values()]

    def apply_retention(self, policy):
        """Evict long-term items that fall outside a retention policy."""
        from core.retention_policy import prune

        return prune(self, policy)

    @staticmethod
    def _text_for(content: Any) -> str:
        return str(getattr(content, "content", content))

    @staticmethod
    def _tokens(value: str) -> set[str]:
        return set(re.findall(r"\w+", value.casefold(), flags=re.UNICODE))

    @staticmethod
    def _similarity(left: set[str], right: set[str]) -> float:
        if not left or not right:
            return 0.0
        return len(left & right) / len(left | right)

    @property
    def size(self) -> int:
        return len(self._items)

    def sync(self) -> None:
        """Refresh from a durable backing store, when one is attached.

        A plain in-memory :class:`CognitiveMemory` has no backing store, so this
        is deliberately a no-op. :class:`core.memory_bridge.DurableCognitiveMemory`
        overrides it to refresh the legacy cache from the durable memory.
        """

    def clear(self) -> None:
        self._items.clear()
        self.semantic_index = SemanticMemoryIndex()
        self.working_memory = WorkingMemory()
        self.episodic_memory = EpisodicMemory()
        self.procedural_memory = ProceduralMemory()
        self.associator = MemoryAssociator()
        self.consolidator = MemoryConsolidator()
