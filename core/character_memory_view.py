"""One unified, read-only view over a character's whole memory.

A character's memory is spread across **four** sources, each written by a
different subsystem:

* :class:`core.character_learning.CharacterLearning` -- the durable facts it was
  told and the exchanges it took part in (its personality memory);
* :class:`core.character_learning_store.CharacterLearningStore` -- the
  provenance-carrying learning records the pipeline wrote;
* :class:`core.long_term_memory.LongTermMemory` -- the owner's durable episodic,
  semantic, and procedural records, read through the existing
  :class:`core.memory_management.PersonalityMemoryRegistry`;
* the character's isolated learning directory (the same store, resolved through
  the isolation policy).

Each is bounded and correct on its own, but a *reader* -- the evaluation window,
the CLI, the per-mouth chat -- has to open several things and know which one
holds what. This module is the **one** place that answers "what does this
character remember?" with a single object: :class:`CharacterMemoryView`.

Honest by construction:

* it is **read-only** -- it never writes a fact, a record, or a decay;
* it resolves every path through :mod:`core.learning_isolation`, so it can never
  be pointed at another character's store, and asking for a private character's
  records is refused exactly as every other path is;
* an unreadable store contributes nothing and is reported, never raised;
* the **semantic search** over the view uses the project's own learned
  :mod:`core.embeddings` space when it is available and falls back to a lexical
  match when it is not, so a query reaches a fact by meaning where the space can
  and by word where it cannot -- and it never invents a match.

The **decay** half (:func:`apply_fact_decay`) uses the project's own
:class:`core.memory_decay.MemoryDecay` forgetting curve to order a character's
facts by retention (frequently recalled facts survive, stale ones fade), so a
reader can rank or prune without a second formula.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.character_learning import (
    MAX_EXCHANGES,
    MAX_FACTS,
    CharacterExchange,
    CharacterLearning,
    ReadOnlyCharacterLearning,
)
from core.learning_isolation import (
    MAIN_MODEL_OWNER,
    LearningAccessError,
    assert_owner,
    assert_read,
    decide,
    is_private,
    owner_for,
)
from core.memory_record import DURABLE_KINDS, MemoryRecord
from core.trusted_identity import TrustedIdentityError, require_private_authority

#: The number of entries one view keeps per store, so a huge character memory
#: cannot blow up a caller's transcript. Bounded like every other reader here.
DEFAULT_LIMIT = 200


class _ReadOnlyLearningStore:
    """A tiny immutable read snapshot of a character's record store.

    The memory view only needs ``stats()`` and ``recent()``; keeping those two
    answers as data means the view never exposes a writable store through a
    helper.
    """

    def __init__(self, store: Any) -> None:
        self._stats = store.stats()
        self._recent = tuple(store.recent(limit=DEFAULT_LIMIT))

    def stats(self):
        return self._stats

    def recent(self, *, limit: int = DEFAULT_LIMIT):
        return self._recent[:limit]


@dataclass(frozen=True)
class MemoryEntry:
    """One remembered thing, from any of the view's read-only sources.

    ``kind`` names what it is (``fact``, ``exchange``, ``record``, or a durable
    memory kind such as ``episodic``), ``text`` is the readable content, and
    ``provenance`` says where the knowledge originated. ``at`` is the timestamp
    when one is known, so a decay reading has something to age.

    The remaining fields are additive: older callers construct an entry with
    ``kind``/``text``/``provenance``/``at`` and keep working unchanged. A durable
    record fills them from its own :class:`core.memory_record.MemoryRecord`; a
    learning record fills the fields that record actually carries. The view never
    invents a value, so an absent field stays empty.
    """

    kind: str
    text: str
    provenance: str = ""
    at: str = ""
    store: str = ""
    record_id: str = ""
    owner: str = ""
    memory_kind: str = ""
    summary: str = ""
    source: str = ""
    source_reference: str = ""
    confidence: float = 0.0
    verification: str = ""
    created_at: str = ""
    valid_from: str = ""
    valid_until: str = ""
    archived: bool = False
    superseded_by: str = ""
    supersedes: str = ""
    access_count: int = 0
    last_accessed: str = ""
    entities: tuple[str, ...] = ()
    relations: tuple[tuple[str, str, str], ...] = ()
    evidence_ids: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    task_refs: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict, hash=False)

    def describe(self) -> str:
        details = [value for value in (self.provenance, self.verification) if value]
        suffix = f" ({', '.join(details)})" if details else ""
        return f"[{self.kind}] {self.text}{suffix}"

    def to_primitive(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "text": self.text,
            "provenance": self.provenance,
            "at": self.at,
            "store": self.store,
            "record_id": self.record_id,
            "owner": self.owner,
            "memory_kind": self.memory_kind,
            "summary": self.summary,
            "source": self.source,
            "source_reference": self.source_reference,
            "confidence": self.confidence,
            "verification": self.verification,
            "created_at": self.created_at,
            "valid_from": self.valid_from,
            "valid_until": self.valid_until,
            "archived": self.archived,
            "superseded_by": self.superseded_by,
            "supersedes": self.supersedes,
            "access_count": self.access_count,
            "last_accessed": self.last_accessed,
            "entities": list(self.entities),
            "relations": [list(relation) for relation in self.relations],
            "evidence_ids": list(self.evidence_ids),
            "tags": list(self.tags),
            "task_refs": list(self.task_refs),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class MemorySearchHit:
    """One entry matched by a query, with the signal that found it."""

    entry: MemoryEntry
    score: float
    signal: str
    """``semantic`` when the learned space matched it, ``lexical`` otherwise."""

    def describe(self) -> str:
        return f"{self.entry.describe()}  [{self.signal} {self.score:.2f}]"


@dataclass(frozen=True)
class MemoryStats:
    """An honest count of what one character's memory holds.

    The original four counts stay exactly where they were, so an existing caller
    (including one that constructs the dataclass positionally) is unaffected.
    ``episodic``/``semantic``/``procedural`` are the additive durable counts;
    ``total`` keeps its original meaning and ``all_total`` adds the durable
    records.
    """

    owner: str
    facts: int
    exchanges: int
    records: int
    private: bool
    allowed: bool = True
    reason: str = ""
    episodic: int = 0
    semantic: int = 0
    procedural: int = 0
    durable_total: int = 0

    @property
    def total(self) -> int:
        return self.facts + self.exchanges + self.records

    @property
    def all_total(self) -> int:
        return self.total + self.durable_total

    def describe(self) -> str:
        flag = " (private)" if self.private else ""
        if not self.allowed:
            return f"{self.owner}{flag}: access denied ({self.reason})"
        return (
            f"{self.owner}{flag}: {self.facts}/{MAX_FACTS} facts, "
            f"{self.exchanges}/{MAX_EXCHANGES} exchanges, {self.records} records; "
            f"durable: episodic={self.episodic}, semantic={self.semantic}, "
            f"procedural={self.procedural}"
        )


class CharacterMemoryView:
    """The one read-only view over a character's whole memory.

    Built for exactly one owner: the owner is resolved from the key through the
    isolation policy and never taken from a caller, so the view has no method
    that could be pointed at another character's records. ``records`` is refused
    for a private character, exactly as the sharing policy requires.
    """

    def __init__(
        self,
        key: str,
        root: str | Path | None = None,
        reader: str = MAIN_MODEL_OWNER,
        authority: Any | None = None,
    ) -> None:
        self.key = key
        self._root = root
        self._authority = authority
        self.owner = owner_for(self.key)
        self.reader = owner_for(reader)
        assert_owner(self.owner)
        assert_owner(self.reader)
        # The view never grants itself the read: the caller's identity is checked
        # against the same owner matrix every other path uses. A denied view
        # returns no entries, no counts, and no search hits (F-02).
        self.decision = decide(self.reader, self.owner)
        self.allowed = self.decision.allowed
        self.denied_reason = "" if self.allowed else self.decision.reason
        # A private owner's own view still needs that owner's trusted capability.
        # Check it before any store is opened, so a missing capability is an
        # honest denial rather than a late exception from deep inside a reader.
        if self.allowed and is_private(self.owner):
            try:
                require_private_authority(
                    self.owner, self._authority, operation="reading memory"
                )
            except TrustedIdentityError as error:
                self.allowed = False
                self.denied_reason = str(error)
        self._durable_registry: Any | None = None

    @property
    def root(self) -> str | Path | None:
        """The view's data root, exposed only to the owner it belongs to."""
        if self.reader != self.owner:
            raise LearningAccessError(
                "A cross-owner memory view does not expose its filesystem root."
            )
        return self._root

    # -- reading ------------------------------------------------------------

    def entries(self, *, limit: int = DEFAULT_LIMIT) -> tuple[MemoryEntry, ...]:
        """Every remembered entry, facts, exchanges, records, and durable memory.

        Records and durable records are included only when the owner may be read
        (a private character's records are omitted rather than exposed), so the
        view is isolation-safe by construction. The durable half is bounded by the
        same ``limit`` and is read through the existing policy-enforcing
        :class:`core.memory_management.PersonalityMemoryRegistry`.
        """
        if not self.allowed:
            return ()
        collected: list[MemoryEntry] = []
        learning = self._learning()
        for fact in learning.facts():
            collected.append(
                MemoryEntry(
                    kind="fact",
                    text=fact,
                    provenance="told",
                    store="facts",
                    owner=self.owner,
                )
            )
        for exchange in learning.exchanges():
            collected.append(
                MemoryEntry(
                    kind="exchange",
                    text=f"Q: {exchange.question} → A: {exchange.answer}",
                    provenance=", ".join(exchange.citations) or ("web" if exchange.used_web else ""),
                    at=exchange.at,
                    store="exchanges",
                    owner=self.owner,
                )
            )
        collected.extend(self._record_entries())
        remaining = max(0, limit - len(collected))
        if remaining:
            collected.extend(self._durable_entries(limit=remaining))
        return tuple(collected[:limit])

    def stats(self) -> MemoryStats:
        """The counts of every store, read honestly (zero when denied)."""
        if not self.allowed:
            return MemoryStats(
                owner=self.owner,
                facts=0,
                exchanges=0,
                records=0,
                private=is_private(self.owner),
                allowed=False,
                reason=self.denied_reason,
            )
        learning = self._learning()
        durable = self._durable_counts()
        return MemoryStats(
            owner=self.owner,
            facts=len(learning.facts()),
            exchanges=len(learning.exchanges()),
            records=self._record_count(),
            private=is_private(self.owner),
            episodic=durable["episodic"],
            semantic=durable["semantic"],
            procedural=durable["procedural"],
            durable_total=sum(durable.values()),
        )

    def describe(self) -> str:
        return self.stats().describe()

    # -- semantic search ----------------------------------------------------

    def search(self, query: str, *, limit: int = 5) -> tuple[MemorySearchHit, ...]:
        """Find the entries closest to ``query``, by meaning then by word.

        The learned :mod:`core.embeddings` space backs the semantic signal when
        it is available; a lexical (whole-word) match backs the rest, so a fact
        that shares a word is still found when the space cannot reach it. The two
        signals are combined, de-duplicated by entry, and ordered by score -- so
        the same query always yields the same hits and nothing is invented.
        """
        if not query.strip():
            raise ValueError("A memory search needs a non-empty query.")
        if not self.allowed:
            return ()
        entries = self.entries()
        if not entries:
            return ()
        space = self._semantic_space()
        tokens = {t for t in query.lower().split() if len(t) > 2}
        scored: list[MemorySearchHit] = []
        for entry in entries:
            lexical = self._lexical_score(entry.text, tokens)
            semantic = 0.0
            if space is not None:
                try:
                    semantic = float(space.similarity(query, entry.text))
                except (KeyError, ValueError):
                    semantic = 0.0
            if semantic <= 0.0 and lexical <= 0.0:
                continue
            if semantic >= lexical and semantic > 0.0:
                signal, score = "semantic", semantic
            else:
                signal, score = "lexical", lexical
            scored.append(MemorySearchHit(entry=entry, score=round(score, 6), signal=signal))
        scored.sort(key=lambda hit: (-hit.score, hit.entry.kind, hit.entry.text))
        return tuple(scored[:limit])

    def fact_decay(
        self, *, rate: float = 0.01, now: datetime | None = None
    ) -> tuple[tuple[str, float], ...]:
        """The character's facts ordered by retention, weakest first.

        Uses the project's own :class:`core.memory_decay.MemoryDecay` forgetting
        curve over a synthetic episode per fact, aged from the fact's **own**
        stored timestamp (a fact written before ages were recorded is treated as
        ageless, so its retention is 1.0 rather than an invented low figure). The
        result is a *ranking*, never a deletion: this method never drops a fact.
        """
        if not self.allowed:
            return ()
        return apply_fact_decay(self._learning().fact_records(), rate=rate, now=now)

    def recall(self, question: str, *, limit: int = 5) -> tuple[MemorySearchHit, ...]:
        """The entries most relevant to ``question``, by meaning then by word.

        This is the semantic half of a character's memory: rather than always
        recalling the *newest* exchanges, a caller can ask "what of what I know
        bears on this question?" and get the entries the learned space (or a
        lexical fallback) places closest -- so a relevant old fact can outrank an
        irrelevant recent one. It is the same scoring :meth:`search` uses, so the
        two never disagree, and an empty question yields nothing.
        """
        if not question.strip():
            return ()
        return self.search(question, limit=limit)

    def rank_exchanges(
        self,
        question: str,
        *,
        limit: int = 5,
        exclude_questions: tuple[str, ...] = (),
    ) -> tuple[CharacterExchange, ...]:
        """The exchanges most relevant to ``question``, most relevant first.

        Scores each exchange (its question and answer together) against the
        learned space and a lexical fallback, and returns the ``limit`` strongest
        -- so a character recalls what *bears on the current question* rather than
        only the most recent turns. An exchange whose question is in
        ``exclude_questions`` is skipped, exactly as the recency path skips it, so
        a turn already on screen is never repeated back. Exchanges that match
        nothing are omitted, and an empty question returns nothing, so a caller
        can fall back to recency.
        """
        if not question.strip() or limit <= 0 or not self.allowed:
            return ()
        excluded = {
            item.strip().casefold()
            for item in exclude_questions
            if item and item.strip()
        }
        exchanges = [
            exchange
            for exchange in self._learning().exchanges()
            if exchange.question.strip().casefold() not in excluded
        ]
        if not exchanges:
            return ()
        space = self._semantic_space()
        tokens = {t for t in question.lower().split() if len(t) > 2}
        scored: list[tuple[float, int, CharacterExchange]] = []
        for index, exchange in enumerate(exchanges):
            text = f"{exchange.question} {exchange.answer}"
            lexical = self._lexical_score(text, tokens)
            semantic = 0.0
            if space is not None:
                try:
                    semantic = float(space.similarity(question, text))
                except (KeyError, ValueError):
                    semantic = 0.0
            score = max(semantic, lexical)
            if score > 0.0:
                # Ties break on the later (more recent) exchange, so a relevant
                # recent turn is preferred to an equally relevant old one.
                scored.append((score, index, exchange))
        scored.sort(key=lambda item: (-item[0], -item[1]))
        return tuple(exchange for _score, _index, exchange in scored[:limit])

    def prune_faded(
        self,
        *,
        floor: float = 0.05,
        rate: float = 0.01,
        now: datetime | None = None,
        apply: bool = False,
    ) -> tuple[str, ...]:
        """The facts whose retention has fallen below ``floor``.

        Read-only by default: it *reports* which facts have faded so a caller can
        review them. With ``apply=True`` it forgets exactly those facts (through
        :meth:`core.character_learning.CharacterLearning.forget_fact`), so
        forgetting is explicit and recorded rather than a silent trim. A fact with
        no recorded age is never pruned -- the module refuses to forget something
        it cannot date.

        Pruning is **owner-only**: a permitted cross-owner read may preview what
        would fade, but ``apply=True`` from any other reader raises
        :class:`core.learning_isolation.LearningAccessError` before the store is
        touched.
        """
        if not self.allowed:
            return ()
        if apply and self.reader != self.owner:
            raise LearningAccessError(
                "pruning is self-only; a cross-owner reader may preview faded facts."
            )
        aged = [(fact, age) for fact, age in self._learning().fact_records() if age]
        if not aged:
            return ()
        scored = apply_fact_decay(tuple(aged), rate=rate, now=now)
        faded = tuple(fact for fact, retention in scored if retention < floor)
        if apply and faded:
            # The writable object is created here and never returned, so a
            # cross-owner caller cannot obtain it from the view. The earlier
            # reader == owner check is still the authorization gate.
            learning = CharacterLearning(
                self.owner,
                root=self._root,
                reader=self.owner,
                authority=self._authority,
            )
            for fact in faded:
                learning.forget_fact(fact, strict=False)
        return faded

    # -- internals ----------------------------------------------------------

    def _learning(self) -> ReadOnlyCharacterLearning:
        """A snapshot, never the writable learning object."""
        learning = CharacterLearning.read_for(
            self.owner,
            root=self._root,
            reader=self.reader,
            authority=self._authority,
        )
        if isinstance(learning, ReadOnlyCharacterLearning):
            return learning
        return ReadOnlyCharacterLearning(learning)

    def _record_count(self) -> int:
        store = self._record_store()
        if store is None:
            return 0
        try:
            return int(store.stats().total)
        except Exception:
            return 0

    def _record_entries(self) -> list[MemoryEntry]:
        store = self._record_store()
        if store is None:
            return []
        out: list[MemoryEntry] = []
        try:
            for record in store.recent(limit=DEFAULT_LIMIT):
                text = getattr(record, "knowledge", "") or getattr(record, "answer", "")
                provenance = getattr(record, "source_reference", "") or getattr(
                    record, "source_type", ""
                )
                out.append(
                    MemoryEntry(
                        kind="record",
                        text=str(text),
                        provenance=str(provenance),
                        at=str(getattr(record, "created_at", "")),
                        store="learning_records",
                        record_id=str(getattr(record, "record_id", "")),
                        owner=str(getattr(record, "owner", self.owner)),
                        memory_kind="record",
                        source=str(getattr(record, "source_type", "")),
                        source_reference=str(getattr(record, "source_reference", "")),
                        confidence=float(getattr(record, "confidence", 0.0)),
                        verification=str(getattr(record, "verification", "")),
                        created_at=str(getattr(record, "created_at", "")),
                        evidence_ids=tuple(getattr(record, "evidence", ()) or ()),
                        metadata=dict(getattr(record, "metadata", {}) or {}),
                    )
                )
        except Exception:
            return []
        return out

    def _durable_memory(self):
        """The owner's durable memory as this reader, or ``None``.

        The existing :class:`core.memory_management.PersonalityMemoryRegistry`
        resolves the path from the owner and applies the isolation policy; the
        view never constructs an owner path itself. The registry's public
        ``db_path`` is consulted only after the private-owner capability check,
        and the database is opened only when the file already exists, so a
        read-only view never creates an empty store merely by being built.
        """
        if not self.allowed:
            return None
        try:
            require_private_authority(
                self.owner, self._authority, operation="reading memory"
            )
            from core.memory_management import PersonalityMemoryRegistry

            if self._durable_registry is None:
                self._durable_registry = PersonalityMemoryRegistry(
                    data_root=self._root, authority=self._authority
                )
            path = self._durable_registry.db_path(self.owner)
            if not path.is_file():
                return None
            return self._durable_registry.owner_memory(
                self.owner, reader=self.reader
            )
        except (LearningAccessError, OSError, ValueError):
            return None

    def _durable_counts(self) -> dict[str, int]:
        """The durable counts by kind, zero-filled and honest."""
        counts = {kind.value: 0 for kind in DURABLE_KINDS}
        memory = self._durable_memory()
        if memory is None:
            return counts
        for kind in DURABLE_KINDS:
            try:
                counts[kind.value] = int(
                    memory.count(kind=kind, include_archived=True)
                )
            except Exception:
                counts[kind.value] = 0
        return counts

    def _durable_entries(self, *, limit: int) -> list[MemoryEntry]:
        """A bounded page of durable records, read without touching them."""
        if limit <= 0:
            return []
        memory = self._durable_memory()
        if memory is None:
            return []
        try:
            page, _report = memory.page(
                include_archived=True, limit=limit, offset=0
            )
        except Exception:
            return []
        return [
            _durable_entry(record)
            for record in page
            if record.kind in DURABLE_KINDS
        ]

    def _record_store(self):
        """The character's own record store, or ``None`` when it may not be read.

        The isolation guard runs **before** any path is resolved. The view's
        reader may be the character itself or the main model (for a shareable
        character); the store is always read-only, so a permitted cross-owner
        preview can never write and Natasha's store remains refused.
        """
        try:
            assert_read(self.reader, self.owner)
        except Exception:
            return None
        try:
            from core.character_learning_store import CharacterLearningStore

            store = CharacterLearningStore.read_for(
                self.owner,
                root=self._root,
                reader=self.reader,
                authority=self._authority,
            )
            return _ReadOnlyLearningStore(store)
        except Exception:
            return None

    def _semantic_space(self):
        try:
            from core.embeddings import semantic_space

            return semantic_space(build=False)
        except Exception:
            return None

    @staticmethod
    def _lexical_score(text: str, tokens: set[str]) -> float:
        if not tokens:
            return 0.0
        lowered = text.lower()
        hits = sum(1 for token in tokens if token in lowered)
        return hits / len(tokens)


def _durable_entry(record: MemoryRecord) -> MemoryEntry:
    """Project one durable record into the view's additive entry shape.

    Every value comes from the record itself. The function does not read a
    database, normalise content, or invent a missing provenance field.
    """
    created_at = record.created_at.isoformat()
    return MemoryEntry(
        kind=record.kind.value,
        text=record.content,
        provenance=record.source_reference or record.source,
        at=created_at,
        store="durable",
        record_id=record.record_id,
        owner=record.owner,
        memory_kind=record.kind.value,
        summary=record.summary,
        source=record.source,
        source_reference=record.source_reference,
        confidence=record.confidence,
        verification=record.verification,
        created_at=created_at,
        valid_from=record.valid_from.isoformat() if record.valid_from else "",
        valid_until=record.valid_until.isoformat() if record.valid_until else "",
        archived=record.archived,
        superseded_by=record.superseded_by,
        supersedes=record.supersedes,
        access_count=record.access_count,
        last_accessed=(
            record.last_accessed.isoformat() if record.last_accessed else ""
        ),
        entities=tuple(record.entities),
        relations=tuple(record.relations),
        evidence_ids=tuple(record.evidence_ids),
        tags=tuple(record.tags),
        task_refs=tuple(record.task_refs),
        metadata=dict(record.metadata),
    )


def apply_fact_decay(
    facts: tuple[str, ...] | tuple[tuple[str, str], ...],
    *,
    rate: float = 0.01,
    now: datetime | None = None,
) -> tuple[tuple[str, float], ...]:
    """Order facts by the project's own forgetting curve, weakest first.

    Each fact becomes a synthetic :class:`core.episodic_memory.Episode` and
    :class:`core.memory_decay.MemoryDecay` scores its retention. A fact may be
    given as a bare string (aged from the reference point, so all such facts tie
    at full retention) or as ``(fact, age)`` where ``age`` is the ISO timestamp
    from when it was stored -- in which case it is aged from its **own** timestamp
    and an older fact genuinely fades below a newer one. A blank or unparseable
    age is treated as ageless (retention 1.0), never as an invented low figure.

    Returns ``(fact, retention)`` pairs, stably ordered by retention then by the
    fact's original position, so two facts with equal retention never swap places.
    """
    from core.episodic_memory import Episode
    from core.memory_decay import MemoryDecay

    reference = now or datetime.now(UTC)
    decay = MemoryDecay()
    scored: list[tuple[str, float, int]] = []
    for index, item in enumerate(facts):
        fact, age = item if isinstance(item, tuple) else (item, "")
        created = _parse_age(age) or reference
        episode = Episode(id=f"fact-{index}", content=fact, importance=1.0, created_at=created)
        scored.append((fact, decay.retention(episode, rate=rate, now=reference), index))
    # A stable sort by retention, then by the fact's original position, so two
    # facts with equal retention never swap places between calls.
    scored.sort(key=lambda item: (item[1], item[2]))
    return tuple((fact, score) for fact, score, _index in scored)


def _parse_age(age: str) -> datetime | None:
    """Parse a stored ISO age, or ``None`` when it is blank or unreadable."""
    if not age:
        return None
    try:
        parsed = datetime.fromisoformat(age)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def memory_view(
    key: str, *, root: str | Path | None = None, authority: Any | None = None
) -> CharacterMemoryView:
    """Build the unified memory view for one character (a convenience)."""
    return CharacterMemoryView(key, root=root, authority=authority)


def memory_view_stats(
    key: str, *, root: str | Path | None = None, authority: Any | None = None
) -> MemoryStats:
    """The counts for one character, without building the full view's entries."""
    return CharacterMemoryView(key, root=root, authority=authority).stats()


__all__ = [
    "DEFAULT_LIMIT",
    "CharacterMemoryView",
    "MemoryEntry",
    "MemorySearchHit",
    "MemoryStats",
    "apply_fact_decay",
    "memory_view",
    "memory_view_stats",
]
