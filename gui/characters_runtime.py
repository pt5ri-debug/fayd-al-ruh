"""The Characters runtime: live, owner-scoped character state for the workspace.

The React Characters workspace used to read only identity metadata. This service
is the Python side of its real runtime:

* the eight owners are read from the same :class:`gui.character_manager.CharacterManagerService`
  the Tkinter Characters window and ``python -m cli characters`` use;
* each row reports the character's real configuration, its model readiness, its
  own memory counts, and its learning counts;
* a detail read returns the character's configuration, memory entries, and
  learning records through the existing isolation policy;
* an explicit *remember* writes one durable fact through the same
  ``CharacterLearning`` store the live mouth reads.

It never opens a private character's memory: Natasha is listed as private and
her memory/learning detail is denied before a store is opened. It never invents a
model, a memory, a record, or a count. Nothing here loads a model, imports Tk, or
reaches the network.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core import language_models
from core.best_effort import best_effort
from core.character_config import CharacterConfig
from core.character_identity import IDENTITY_OWNERS, identity_for
from core.character_memory_view import CharacterMemoryView
from core.cloud_model import cloud_status
from core.learning_isolation import MAIN_MODEL_OWNER, PRIVATE_REASONS, is_private, owner_for
from core.trusted_identity import TrustedIdentityError

from gui.character_manager import CharacterManagerService

DEFAULT_DETAIL_LIMIT = 20
MAX_DETAIL_LIMIT = 50
MAX_FACT_CHARS = 2_000
MAX_QUERY_CHARS = 4_000


class CharactersRuntimeError(Exception):
    """One honest, user-facing failure from the Characters runtime."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status: int = 409,
        next_step: str = "",
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.next_step = next_step
        self.retryable = retryable


@dataclass(frozen=True)
class CharacterRuntimeRow:
    """One character's live state, without its memory entries."""

    key: str
    name: str
    role: str
    mouth: str
    private: bool
    available: bool
    reason: str
    ready: bool
    readiness: str
    readiness_detail: str
    readiness_hint: str
    model: str
    model_key: str
    facts: int
    exchanges: int
    records: int
    active: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.name,
            "role": self.role,
            "mouth": self.mouth,
            "private": self.private,
            "available": self.available,
            "reason": self.reason,
            "ready": self.ready,
            "readiness": self.readiness,
            "readiness_detail": self.readiness_detail,
            "readiness_hint": self.readiness_hint,
            "model": self.model,
            "model_key": self.model_key,
            "facts": self.facts,
            "exchanges": self.exchanges,
            "records": self.records,
            "active": self.active,
        }


@dataclass(frozen=True)
class CharactersSnapshot:
    active: str
    conversation: dict[str, Any]
    characters: tuple[CharacterRuntimeRow, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "active": self.active,
            "conversation": dict(self.conversation),
            "characters": [row.as_dict() for row in self.characters],
        }


class CharactersRuntime:
    """One live view over the characters the project already has."""

    def __init__(
        self,
        *,
        data_root: str | Path | None = None,
        manager: CharacterManagerService | None = None,
    ) -> None:
        self._data_root = Path(data_root) if data_root is not None else None
        self._manager = manager or CharacterManagerService(data_root=self._data_root)

    # -- catalog -----------------------------------------------------------
    def catalog(self, *, active: str = "", service: Any | None = None) -> CharactersSnapshot:
        """Every owner's live state, plus the active conversation summary."""
        active_owner = self._active_owner(active)
        summaries = {row.key: row for row in self._manager.summaries()}
        rows = tuple(
            self._row(owner, summaries.get(owner), active_owner)
            for owner in IDENTITY_OWNERS
        )
        return CharactersSnapshot(
            active=active_owner,
            conversation=self._conversation(service, active_owner),
            characters=rows,
        )

    def detail(
        self,
        key: str,
        *,
        active: str = "",
        service: Any | None = None,
        query: str = "",
        limit: int = DEFAULT_DETAIL_LIMIT,
    ) -> dict[str, Any]:
        """One character's configuration, memory, and learning state."""
        owner = self._owner(key)
        snapshot = self.catalog(active=active, service=service)
        row = next((item for item in snapshot.characters if item.key == owner), None)
        if row is None:
            raise CharactersRuntimeError(
                "UNKNOWN_CHARACTER", f"Unknown character {key!r}.", status=400
            )
        bounded = max(1, min(MAX_DETAIL_LIMIT, int(limit)))
        text_query = str(query or "").strip()
        if len(text_query) > MAX_QUERY_CHARS:
            raise CharactersRuntimeError(
                "QUERY_TOO_LONG",
                f"A memory query may be at most {MAX_QUERY_CHARS} characters.",
                status=400,
            )
        return {
            "active": snapshot.active,
            "conversation": dict(snapshot.conversation),
            "character": row.as_dict(),
            "config": self._config_payload(self._config(owner)),
            "memory": self._memory_payload(owner, query=text_query, limit=bounded),
            "learning": self._learning_payload(owner, limit=bounded),
        }

    def remember(self, key: str, fact: str, *, active: str = "") -> dict[str, Any]:
        """Write one durable fact to a character's own memory.

        The write goes through the manager's own ``remember_fact`` path, so the
        live mouth's next answer reads it. A private character is refused before
        the store is opened; a blank fact is refused.
        """
        owner = self._owner(key)
        text = str(fact or "").strip()
        if not text:
            raise CharactersRuntimeError("EMPTY_FACT", "Type a fact to remember.", status=400)
        if len(text) > MAX_FACT_CHARS:
            raise CharactersRuntimeError(
                "FACT_TOO_LONG",
                f"A fact may be at most {MAX_FACT_CHARS} characters.",
                status=400,
            )
        if is_private(owner):
            raise CharactersRuntimeError(
                "PRIVATE_CHARACTER",
                PRIVATE_REASONS.get(owner, "That character's memory is private."),
                status=403,
                next_step="Choose a shareable character.",
            )
        try:
            created = self._manager.remember_fact(owner, text)
        except (TrustedIdentityError, ValueError) as error:
            raise CharactersRuntimeError(
                "MEMORY_REFUSED",
                f"The fact could not be stored ({type(error).__name__}).",
                status=409,
            ) from error
        detail = self.detail(owner, active=active or owner)
        detail["created"] = bool(created)
        return detail

    # -- internals ---------------------------------------------------------
    def _active_owner(self, active: str) -> str:
        wanted = str(active or "").strip()
        if not wanted:
            return "jarvis"
        try:
            return identity_for(wanted).owner
        except (ValueError, KeyError):
            return "jarvis"

    def _owner(self, key: str) -> str:
        try:
            return owner_for(str(key or "").strip())
        except (ValueError, KeyError) as error:
            raise CharactersRuntimeError(
                "UNKNOWN_CHARACTER", f"Unknown character {key!r}.", status=400
            ) from error

    def _config(self, owner: str) -> CharacterConfig | None:
        try:
            return self._manager.config(owner)
        except (ValueError, KeyError, OSError):
            return None

    def _row(self, owner: str, summary: Any, active: str) -> CharacterRuntimeRow:
        identity = identity_for(owner)
        config = self._config(owner)
        private = bool(identity.private)
        facts = exchanges = records = 0
        if not private:
            try:
                facts, exchanges, _ratio = self._manager.memory_fill(owner)
            except Exception as error:
                with best_effort("read a character's memory counts"):
                    raise error
                facts = exchanges = 0
            try:
                records = int(self._manager.stats(owner).total)
            except Exception as error:
                with best_effort("read a character's learning count"):
                    raise error
                records = 0
        readiness, detail, hint, model, model_key = self._readiness(
            owner, identity.mouth, config, private
        )
        return CharacterRuntimeRow(
            key=owner,
            name=str(getattr(summary, "name", "") or identity.name),
            role=str(getattr(summary, "role", "") or identity.role),
            mouth=identity.mouth,
            private=private,
            available=not private,
            reason=(
                PRIVATE_REASONS.get(
                    owner, "Private memory owner: not available in the shared workspace."
                )
                if private
                else ""
            ),
            ready=readiness == "ready",
            readiness=readiness,
            readiness_detail=detail,
            readiness_hint=hint,
            model=model,
            model_key=model_key,
            facts=facts,
            exchanges=exchanges,
            records=records,
            active=owner == active,
        )

    def _readiness(
        self,
        owner: str,
        mouth: str,
        config: CharacterConfig | None,
        private: bool,
    ) -> tuple[str, str, str, str, str]:
        if private:
            return (
                "private",
                "This character's records are private to this workspace.",
                "Choose a shareable character.",
                "",
                "",
            )
        if mouth == language_models.MOUTH_SOURCES:
            return (
                "ready",
                "The grounded source assistant uses the project corpus; no downloaded model is required.",
                "",
                "Project corpus (retrieval)",
                "",
            )
        if mouth == language_models.MOUTH_CLOUD:
            provider = (config.model.provider if config is not None else "") or None
            model_name = (config.model.model if config is not None else "") or None
            try:
                status = cloud_status(provider=provider, model=model_name, probe=False)
            except Exception as error:
                return (
                    "model-missing",
                    f"The cloud provider could not be resolved ({type(error).__name__}).",
                    "",
                    "",
                    "",
                )
            return (
                "ready" if status.available else "needs-key",
                status.summary(),
                status.hint,
                f"{status.provider} · {status.model}",
                "",
            )
        chosen = ""
        if config is not None and config.model.active:
            chosen = (config.model.key or "").strip()
        model = language_models.find_language_model(mouth, chosen) if chosen else None
        if model is None:
            model = language_models.ready_language_model(mouth)
        if model is not None and model.available:
            return (
                "ready",
                f"{model.title} is installed and available.",
                "",
                model.title,
                model.key,
            )
        if chosen:
            missing = language_models.find_language_model(mouth, chosen)
            if missing is not None:
                return (
                    "model-missing",
                    f"The configured model {missing.title} is not on disk.",
                    missing.detail,
                    missing.title,
                    missing.key,
                )
        default_key = language_models.default_language_model_key(mouth)
        default = language_models.find_language_model(mouth, default_key) if default_key else None
        detail = (
            default.detail
            if default is not None
            else "No language model is installed for this character."
        )
        return (
            "model-missing",
            detail,
            "Download a model for this character, or choose one that is already installed.",
            default.title if default is not None else "",
            default.key if default is not None else "",
        )

    def _conversation(self, service: Any | None, active: str) -> dict[str, Any]:
        if service is None:
            return {"id": "", "messages": 0, "active_character": active}
        try:
            conversation = service.mode.conversation
            messages = [
                message
                for message in conversation.messages
                if str(
                    getattr(
                        getattr(message, "role", ""),
                        "value",
                        getattr(message, "role", ""),
                    )
                )
                in {"user", "assistant"}
            ]
            return {
                "id": str(getattr(conversation, "id", "")),
                "messages": len(messages),
                "active_character": active,
            }
        except Exception as error:
            with best_effort("read the active conversation summary"):
                raise error
            return {"id": "", "messages": 0, "active_character": active}

    def _config_payload(self, config: CharacterConfig | None) -> dict[str, Any] | None:
        if config is None:
            return None
        return {
            "name": config.general.name,
            "description": config.general.description,
            "role": config.general.role,
            "active": config.general.active,
            "personality": {
                "traits": list(config.personality.traits),
                "communication_style": config.personality.communication_style,
                "reasoning_style": config.personality.reasoning_style,
                "formality": config.personality.formality,
                "emotional_expression": config.personality.emotional_expression,
                "response_length": config.personality.response_length,
                "preferred_language": config.personality.preferred_language,
                "rules": list(config.personality.rules),
                "objectives": list(config.personality.objectives),
            },
            "model": {
                "key": config.model.key,
                "provider": config.model.provider,
                "model": config.model.model,
                "temperature": config.model.temperature,
                "top_p": config.model.top_p,
                "context_length": config.model.context_length,
                "max_tokens": config.model.max_tokens,
                "active": config.model.active,
            },
            "voice": {
                "engine": config.voice.engine,
                "voice": config.voice.voice,
                "language": config.voice.language,
                "speed": config.voice.speed,
                "pitch": config.voice.pitch,
                "volume": config.voice.volume,
                "active": config.voice.active,
            },
            "learning": {
                "enabled": config.learning.enabled,
                "mode": config.learning.mode,
                "learn_from_model": config.learning.learn_from_model,
                "learn_from_internet": config.learning.learn_from_internet,
                "effective_sharing": config.effective_sharing,
            },
            "knowledge": {
                "limit": config.knowledge.limit,
                "max_chars": config.knowledge.max_chars,
                "passage_chars": config.knowledge.passage_chars,
                "effective_training": config.effective_training,
            },
        }

    def _memory_payload(self, owner: str, *, query: str, limit: int) -> dict[str, Any]:
        if is_private(owner):
            return {
                "allowed": False,
                "reason": PRIVATE_REASONS.get(owner, "This character's memory is private."),
                "stats": {
                    "facts": 0,
                    "exchanges": 0,
                    "records": 0,
                    "episodic": 0,
                    "semantic": 0,
                    "procedural": 0,
                    "durable_total": 0,
                    "all_total": 0,
                },
                "entries": [],
            }
        try:
            view = CharacterMemoryView(owner, root=self._data_root, reader=MAIN_MODEL_OWNER)
            stats = view.stats()
            hits = view.recall(query, limit=limit) if query.strip() else ()
            entries = (
                tuple(hit.entry for hit in hits)
                if query.strip()
                else view.entries(limit=limit)
            )
        except Exception as error:
            with best_effort("read a character's memory view"):
                raise error
            return {
                "allowed": False,
                "reason": f"The memory store could not be read ({type(error).__name__}).",
                "stats": {
                    "facts": 0,
                    "exchanges": 0,
                    "records": 0,
                    "episodic": 0,
                    "semantic": 0,
                    "procedural": 0,
                    "durable_total": 0,
                    "all_total": 0,
                },
                "entries": [],
            }
        return {
            "allowed": bool(stats.allowed),
            "reason": "" if stats.allowed else stats.reason,
            "stats": {
                "facts": stats.facts,
                "exchanges": stats.exchanges,
                "records": stats.records,
                "episodic": stats.episodic,
                "semantic": stats.semantic,
                "procedural": stats.procedural,
                "durable_total": stats.durable_total,
                "all_total": stats.all_total,
            },
            "entries": [self._entry_payload(entry) for entry in entries],
        }

    @staticmethod
    def _entry_payload(entry: Any) -> dict[str, Any]:
        return {
            "kind": str(getattr(entry, "kind", "")),
            "text": str(getattr(entry, "text", "")),
            "provenance": str(getattr(entry, "provenance", "")),
            "at": str(getattr(entry, "at", "")),
            "store": str(getattr(entry, "store", "")),
            "record_id": str(getattr(entry, "record_id", "")),
            "confidence": float(getattr(entry, "confidence", 0.0) or 0.0),
            "verification": str(getattr(entry, "verification", "")),
        }

    def _learning_payload(self, owner: str, *, limit: int) -> dict[str, Any]:
        if is_private(owner):
            return {
                "allowed": False,
                "reason": PRIVATE_REASONS.get(owner, "This character's learning is private."),
                "stats": {"total": 0, "by_status": {}, "by_source": {}, "latest": ""},
                "records": [],
            }
        try:
            stats = self._manager.stats(owner)
            records = self._manager.records(owner, limit=limit)
        except Exception as error:
            with best_effort("read a character's learning stats"):
                raise error
            return {
                "allowed": False,
                "reason": f"The learning store could not be read ({type(error).__name__}).",
                "stats": {"total": 0, "by_status": {}, "by_source": {}, "latest": ""},
                "records": [],
            }
        return {
            "allowed": True,
            "reason": "",
            "stats": {
                "total": stats.total,
                "by_status": dict(stats.by_status),
                "by_source": dict(stats.by_source),
                "latest": stats.latest,
            },
            "records": [
                {
                    "record_id": record.record_id,
                    "status": record.learning_status,
                    "text": record.knowledge or record.answer,
                    "source_type": record.source_type,
                    "confidence": record.confidence,
                    "created_at": record.created_at,
                }
                for record in records
            ],
        }


__all__ = [
    "DEFAULT_DETAIL_LIMIT",
    "MAX_DETAIL_LIMIT",
    "MAX_FACT_CHARS",
    "MAX_QUERY_CHARS",
    "CharacterRuntimeRow",
    "CharactersRuntime",
    "CharactersRuntimeError",
    "CharactersSnapshot",
]
