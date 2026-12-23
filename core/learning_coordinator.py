"""The learning coordinator: one governed entry point for the whole learning system.

Phase 3 requires a **learning coordinator** and a **learning event processor**,
and it requires the seven personalities to keep separate experience-based
learning records, separate procedural learning, and separate feedback history --
with Natasha excluded from any aggregated dataset the primary model would use.

This module is that coordinator. It wires the four pipelines
(:mod:`core.knowledge_learning`, :mod:`core.experience_learning`,
:mod:`core.feedback_processing`, :mod:`core.pattern_learning`) over one durable
:class:`~core.learning_store.LearningStore` per owner and exposes one API. It does
**not** re-implement any of them.

**Isolation is structural.** A coordinator is built for exactly one ``owner`` and
resolves that owner's store through :mod:`core.learning_isolation`, so a
cross-personality call is refused *before* any path is resolved. ``learn_from``
(the controlled sharing interface) refuses Natasha for the primary model, and
``dataset_owners`` -- the owners whose records may enter an aggregated dataset --
always excludes her.

**Honest by construction.** Nothing here trusts generated text, promotes a weak
pattern, or claims improvement without a measured comparison; and nothing here
modifies model weights or personality training datasets.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.experience_learning import (
    ExperienceLearningPipeline,
    ExperienceLearningResult,
    ExperienceRecord,
)
from core.feedback_processing import FeedbackOutcome, FeedbackProcessor
from core.knowledge_graph import KnowledgeGraph
from core.knowledge_learning import (
    KnowledgeLearningPipeline,
    KnowledgeLearningResult,
)
from core.knowledge_validation import KnowledgeClaim
from core.learning_audit import (
    EVENT_MEMORY_MUTATION,
    EVENT_MEMORY_PROMOTION,
    LearningAudit,
)
from core.learning_events import LearningEvent
from core.learning_isolation import (
    MAIN_MODEL_OWNER,
    PRIVATE_OWNERS,
    SHAREABLE_OWNERS,
    LearningAccessError,
    assert_owner,
    is_main_model,
    is_private,
    owner_for,
)
from core.learning_store import LearningStore
from core.long_term_memory import LongTermMemory
from core.memory_management import PersonalityMemoryRegistry
from core.memory_promotion import promote_memory_records
from core.memory_reference_validation import (
    MODE_OFF,
    MemoryReferenceValidator,
    ReferenceValidationMode,
)
from core.pattern_learning import PatternLearning, PatternReport
from core.trusted_identity import TrustedActor

#: The file name the durable learning store uses inside an owner's folder.
LEARNING_DB_NAME = "learning.sqlite3"

#: The file name the owner's long-term memory uses (shared with Phase 2).
MEMORY_DB_NAME = "memory.sqlite3"


@dataclass
class CoordinatorStatus:
    """An honest snapshot of one owner's learning state."""

    owner: str
    is_main_model: bool
    private: bool
    events: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    procedures: int = 0
    trusted_procedures: int = 0
    lessons: int = 0
    feedback: int = 0
    version: int = 0

    def describe(self) -> str:
        parts = ", ".join(f"{kind}={count}" for kind, count in sorted(self.counts.items()))
        return (
            f"learning for {self.owner} ({'main model' if self.is_main_model else 'character'}"
            f"{', private' if self.private else ''}): {parts}; "
            f"procedures={self.procedures} (trusted={self.trusted_procedures}); "
            f"lessons={self.lessons}; feedback={self.feedback}; version={self.version}"
        )

    def to_primitive(self) -> dict[str, Any]:
        """The snapshot as plain JSON-able data, for ``--json`` callers."""
        return {
            "owner": self.owner,
            "is_main_model": self.is_main_model,
            "private": self.private,
            "events": self.events,
            "counts": dict(self.counts),
            "procedures": self.procedures,
            "trusted_procedures": self.trusted_procedures,
            "lessons": self.lessons,
            "feedback": self.feedback,
            "version": self.version,
        }


class LearningCoordinator:
    """The one owner's learning system: knowledge, experience, feedback, patterns.

    When a :class:`core.memory_api.MemorySession` is supplied, the experience
    and feedback pipelines capture durable memory through that session, so the
    controller's learning path keeps the session's authorization and mutation
    audit instead of writing around it. Without a session the coordinator keeps
    the existing low-level compatibility path.
    """

    def __init__(
        self,
        owner: str,
        *,
        graph: KnowledgeGraph | None = None,
        ontology: Any = None,
        learner: Any = None,
        memory: LongTermMemory | None = None,
        store: LearningStore | None = None,
        data_root: str | Path | None = None,
        registry: PersonalityMemoryRegistry | None = None,
        authority: TrustedActor | None = None,
        session: Any | None = None,
        audit: LearningAudit | None = None,
        reference_validator: MemoryReferenceValidator | None = None,
        reference_validation: ReferenceValidationMode | str | None = None,
    ) -> None:
        self.owner = owner_for(owner)
        assert_owner(self.owner)
        if session is not None:
            session_actor = owner_for(getattr(session, "actor", self.owner))
            if session_actor != self.owner:
                raise LearningAccessError(
                    "A learning coordinator session must act as its owner."
                )
        self._authority = authority
        self._session = session
        self._audit = audit or (getattr(session, "audit", None) if session is not None else None)
        self._reference_validator = reference_validator or getattr(
            session, "reference_validator", None
        )
        self._reference_validation = (
            getattr(session, "reference_validation", MODE_OFF)
            if reference_validation is None
            else reference_validation
        )
        self._registry = registry or PersonalityMemoryRegistry(
            data_root=data_root, authority=authority
        )
        base = self._base_dir(data_root)
        resolved_memory = memory or self._registry.owner_memory(
            self.owner, reader=self.owner
        )
        if not isinstance(resolved_memory, LongTermMemory):
            raise LearningAccessError(
                "A learning coordinator requires its own writable memory store."
            )
        self.memory = resolved_memory
        self.store = store or LearningStore(
            self.owner,
            base / LEARNING_DB_NAME,
            storage_registry=self._registry.storage_registry,
            authority=authority,
        )
        self.knowledge = KnowledgeLearningPipeline(
            graph if graph is not None else KnowledgeGraph(),
            ontology=ontology,
            learner=learner,
            store=self.store,
            owner=self.owner,
        )
        self.experience = ExperienceLearningPipeline(
            self.memory,
            store=self.store,
            owner=self.owner,
            capture=self._capture_memory,
        )
        self.feedback = FeedbackProcessor(
            self.memory,
            store=self.store,
            owner=self.owner,
            capture=self._capture_memory,
        )
        self.patterns = PatternLearning(self.memory, store=self.store, owner=self.owner)

    def _capture_memory(self, content: str, **kwargs: Any) -> Any:
        """Write through the session when present, else the low-level engine."""
        if self._session is not None:
            return self._session.remember(content, **kwargs)
        return self.memory.capture(content, **kwargs)

    def _base_dir(self, data_root: str | Path | None) -> Path:
        """The owner's own folder, resolved through the storage registry."""
        return self._registry.storage_registry.learning_dir(self.owner)

    # -- the four pipelines, through one API ------------------------------
    def learn_knowledge(
        self,
        text: str,
        *,
        source: str = "system",
        source_reference: str = "",
        confidence: float = 0.5,
        claims: Iterable[KnowledgeClaim] | None = None,
    ) -> KnowledgeLearningResult:
        """Learn a knowledge item through the Phase-1 core."""
        return self.knowledge.learn(
            text, source=source, source_reference=source_reference, confidence=confidence, claims=claims
        )

    def learn_claim(
        self, claim: KnowledgeClaim, *, source: str | None = None, source_reference: str = ""
    ) -> KnowledgeLearningResult:
        """Learn one structured claim."""
        return self.knowledge.learn_claim(claim, source=source, source_reference=source_reference)

    def learn_experience(self, experience: ExperienceRecord) -> ExperienceLearningResult:
        """Capture and evaluate one experience through the Phase-2 memory."""
        return self.experience.learn(experience)

    def record_feedback(self, kind: str, subject: str, **kwargs: Any) -> FeedbackOutcome:
        """Process one feedback record (explicit or inferred)."""
        return self.feedback.process(kind, subject, **kwargs)

    def extract_patterns(self, *, limit: int = 500) -> PatternReport:
        """Extract versioned procedures from the stored experiences."""
        return self.patterns.extract(limit=limit)

    # -- controlled sharing ------------------------------------------------
    def learn_from(self, source_owner: str, *, reader: str | None = None) -> tuple[LearningEvent, ...]:
        """Learn from another owner's **trusted** records, under the policy.

        Refuses a private owner (Natasha) *before* resolving any path, and copies
        only the **knowledge** -- the statement and its provenance -- never the
        private exchange (a question/answer pair). Each accepted record becomes a
        **new**, verified memory owned by this coordinator's owner, plus a learning
        event, so the two stores stay separate and the copy is traceable.
        """
        target = owner_for(source_owner)
        actor = reader or self.owner
        if target == self.owner:
            raise LearningAccessError("An owner cannot learn from itself.")
        if is_main_model(actor) and target in PRIVATE_OWNERS:
            raise LearningAccessError(
                f"{target} is private; the main model may not learn from it."
            )
        if not is_main_model(actor):
            raise LearningAccessError(
                "Only the main model may learn from another owner through this interface."
            )
        # One controlled promotion gate (F-04): authorization, the private
        # refusal, and the evidence rule live in core.memory_promotion; this
        # method only records the learning events the promotion produced.
        outcome = promote_memory_records(
            actor,
            target,
            registry=self._registry,
            evidence=("trusted source records",),
            verify=True,
            reference_validator=self._reference_validator,
            reference_validation=self._reference_validation,
        )
        if self._audit is not None:
            self._audit.log(
                EVENT_MEMORY_PROMOTION,
                actor=self.owner,
                owner=target,
                detail=outcome.describe(),
            )
            if outcome.count:
                self._audit.log(
                    EVENT_MEMORY_MUTATION,
                    actor=self.owner,
                    owner=target,
                    detail=f"promoted {outcome.count} record(s) from {target}",
                )
        events: list[LearningEvent] = []
        for promoted in outcome.promoted:
            copied = self.memory.get(promoted.target_record_id)
            if copied is None:
                continue
            events.append(
                LearningEvent(
                    kind="knowledge",
                    target=copied.summary or copied.content[:120],
                    owner=self.owner,
                    source="character",
                    source_reference=target,
                    summary=f"learned from {target}",
                    after=copied.record_id,
                    applied=True,
                    confidence=copied.confidence,
                    metadata={
                        "source_owner": target,
                        "source_record": promoted.source_record_id,
                    },
                )
            )
        if events and self.store is not None:
            version = self.store.next_version()
            from dataclasses import replace

            events = [replace(event, version=str(version)) for event in events]
            self.store.record_many(events)
        return tuple(events)

    # -- reading -----------------------------------------------------------
    def status(self) -> CoordinatorStatus:
        """An honest snapshot of this owner's learning state."""
        procedures = self.patterns.procedures()
        return CoordinatorStatus(
            owner=self.owner,
            is_main_model=is_main_model(self.owner),
            private=is_private(self.owner),
            events=self.store.count() if self.store is not None else 0,
            counts=self.store.counts_by_kind() if self.store is not None else {},
            procedures=len(procedures),
            trusted_procedures=len(self.patterns.trusted_procedures()),
            lessons=len(self.experience.lessons()),
            feedback=len(self.feedback.active()),
            version=self.store.version if self.store is not None else 0,
        )

    def history(self, *, kind: str | None = None, limit: int = 100) -> tuple[LearningEvent, ...]:
        """This owner's learning history, newest first."""
        if self.store is None:
            return ()
        events, _ = self.store.events(kind=kind, limit=limit)
        return tuple(events)

    def rollback(self, version: int, *, reason: str = "") -> tuple[LearningEvent, ...]:
        """Roll this owner's learning back to ``version`` (append-only)."""
        if self.store is None:
            return ()
        return tuple(self.store.rollback(version, reason=reason))

    def dataset_owners(self, *, include_private: bool = False) -> tuple[str, ...]:
        """The owners whose learning may enter an aggregated dataset.

        The primary model's dataset is the main model **plus the shareable
        characters**; Natasha is excluded unless ``include_private`` is explicitly
        passed, and even then this method reports the exclusion honestly through
        :meth:`dataset_summary`.
        """
        owners = [MAIN_MODEL_OWNER, *SHAREABLE_OWNERS]
        if include_private:
            owners.extend(sorted(PRIVATE_OWNERS))
        return tuple(owners)

    def dataset_summary(self) -> str:
        """The one honest line about what an aggregated dataset would contain."""
        excluded = ", ".join(sorted(PRIVATE_OWNERS))
        return (
            f"aggregated learning dataset: {len(self.dataset_owners())} owner(s) "
            f"({MAIN_MODEL_OWNER} + {len(SHAREABLE_OWNERS)} shareable characters); "
            f"excluded: {excluded}"
        )

    def describe(self) -> str:
        return self.status().describe()


class LearningEventProcessor:
    """Process the queued learning events of one or more owners, incrementally.

    The processor is what makes learning *incremental* rather than a full rescan:
    it keeps a cursor per owner (the last event id it processed) and only acts on
    the events after it. Nothing here runs on its own -- a caller drains the queue
    explicitly.
    """

    def __init__(self) -> None:
        self._cursors: dict[str, str] = {}

    def pending(self, coordinator: LearningCoordinator, *, limit: int = 100) -> tuple[LearningEvent, ...]:
        """The events this processor has not yet seen for ``coordinator``."""
        cursor = self._cursors.get(coordinator.owner, "")
        events = coordinator.history(limit=limit)
        if not cursor:
            return tuple(reversed(events))  # oldest first on the first drain
        seen = False
        pending: list[LearningEvent] = []
        for event in reversed(events):  # oldest first
            if seen:
                pending.append(event)
            elif event.event_id == cursor:
                seen = True
        return tuple(pending) if seen else tuple(reversed(events))

    def drain(
        self, coordinator: LearningCoordinator, *, limit: int = 100
    ) -> tuple[LearningEvent, ...]:
        """Advance the cursor past everything currently queued and return it."""
        pending = self.pending(coordinator, limit=limit)
        if pending:
            self._cursors[coordinator.owner] = pending[-1].event_id
        return pending

    def cursor(self, owner: str) -> str:
        return self._cursors.get(owner_for(owner), "")

    def reset(self, owner: str | None = None) -> None:
        """Forget a cursor (or every cursor) so the next drain starts over."""
        if owner is None:
            self._cursors.clear()
        else:
            self._cursors.pop(owner_for(owner), None)


def coordinator_for(
    owner: str,
    *,
    graph: KnowledgeGraph | None = None,
    ontology: Any = None,
    learner: Any = None,
    data_root: str | Path | None = None,
    store: LearningStore | None = None,
    authority: TrustedActor | None = None,
    reference_validator: MemoryReferenceValidator | None = None,
    reference_validation: ReferenceValidationMode | str = MODE_OFF,
) -> LearningCoordinator:
    """Build one owner's coordinator (its own store and memory, resolved safely)."""
    return LearningCoordinator(
        owner,
        graph=graph,
        ontology=ontology,
        learner=learner,
        data_root=data_root,
        store=store,
        authority=authority,
        reference_validator=reference_validator,
        reference_validation=reference_validation,
    )


def build_default_coordinator(
    *,
    graph: KnowledgeGraph | None = None,
    ontology: Any = None,
    learner: Any = None,
    data_root: str | Path | None = None,
) -> LearningCoordinator:
    """The primary model's coordinator (the main model owner)."""
    return LearningCoordinator(
        MAIN_MODEL_OWNER,
        graph=graph,
        ontology=ontology,
        learner=learner,
        data_root=data_root,
    )


__all__ = [
    "LEARNING_DB_NAME",
    "MEMORY_DB_NAME",
    "CoordinatorStatus",
    "LearningCoordinator",
    "LearningEventProcessor",
    "build_default_coordinator",
    "coordinator_for",
]
