"""Configuration for Natasha, the project's conversational companion.

Every tunable lives in this one place: the model and server, timeouts, how much
context is sent, and where the database sits. Nothing here duplicates a setting
that already exists elsewhere in Fayd Al-Ruh, and no absolute path is hard-coded
-- the data folder is discovered through :mod:`core.paths`, exactly like the rest
of the project, so a source checkout, a frozen build, and ``FAYD_DATA_DIR`` all
resolve correctly.

Natasha is a *conversational companion layer*, not the cognitive core: this
configuration never touches entities, relations, evidence, beliefs, or the
knowledge graph.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

from core.storage_registry import StorageRegistry

from companion.model import (
    BACKEND_AUTO,
    BACKEND_NAMES,
    DEFAULT_GPU_LAYERS,
    DEFAULT_KEEP_ALIVE,
    DEFAULT_MAX_TOKENS,
    DEFAULT_MODEL,
    DEFAULT_OLLAMA_URL,
    DEFAULT_REPLY_CONTEXT,
    DEFAULT_THREADS,
    MAX_CONTEXT,
)

#: Environment overrides, following the project's ``FAYD_*`` convention, so a
#: user can point Natasha elsewhere without editing code.
ENV_MODEL = "FAYD_NATASHA_MODEL"
ENV_BACKEND = "FAYD_NATASHA_BACKEND"
ENV_MODEL_FILE = "FAYD_NATASHA_MODEL_FILE"
ENV_OLLAMA_URL = "FAYD_NATASHA_OLLAMA_URL"
ENV_DB = "FAYD_NATASHA_DB"
ENV_TIMEOUT = "FAYD_NATASHA_TIMEOUT"
ENV_THINK = "FAYD_NATASHA_THINK"
ENV_MAX_TOKENS = "FAYD_NATASHA_MAX_TOKENS"
ENV_CONTEXT = "FAYD_NATASHA_CONTEXT"
ENV_THREADS = "FAYD_NATASHA_THREADS"

#: Default name of the database file inside the writable data folder.
DEFAULT_DB_FILENAME = "companion.db"

#: Where backups are written, relative to the database's own folder.
BACKUP_DIRNAME = "companion-backups"


def default_db_path() -> Path:
    """Where Natasha's SQLite database lives (the git-ignored ``data/`` folder)."""
    return StorageRegistry().legacy_path("companion")


def backup_dir(db_path: Path | None = None) -> Path:
    """The folder that holds rotated backups for a database file."""
    return (db_path or default_db_path()).parent / BACKUP_DIRNAME


@dataclass(frozen=True)
class CompanionConfig:
    """Everything that configures Natasha, resolved in one object.

    The fields are deliberately explicit rather than a loose dict so a caller
    (and a test) can see exactly what is configurable. ``persistent=False`` keeps
    the whole companion in memory -- useful for a test, or for a user who wants
    no lasting record at all.
    """

    # -- model connection -------------------------------------------------
    model: str = DEFAULT_MODEL
    #: Which runtime speaks for Natasha: ``auto`` (prefer the in-process GGUF when
    #: the extra and a model file are present, else Ollama), ``gguf`` (force the
    #: in-process model), or ``ollama`` (force the server). ``auto`` means a user
    #: who only has Ollama keeps working, and a user who downloads the weights gets
    #: the daemon-free runtime without changing a flag.
    backend: str = BACKEND_AUTO
    #: An explicit GGUF file to load, overriding the folder scan. ``None`` uses
    #: ``data/natasha`` (the registry, then the largest ``.gguf``).
    model_file: Path | None = None
    base_url: str = DEFAULT_OLLAMA_URL
    #: How long to wait for one reply before reporting a failure. Sized for a
    #: *non-reasoning* turn on a CPU-only machine, which is seconds to a minute --
    #: not the several minutes a hidden reasoning trace used to take.
    timeout: float = 180.0
    temperature: float = 0.8
    #: Cap on the reply. A companion turn is a short, conversational answer, so a
    #: few hundred tokens is plenty; a large cap only makes a runaway reply slow.
    max_tokens: int = DEFAULT_MAX_TOKENS
    #: Whether a reasoning model may emit its hidden reasoning trace. **Off by
    #: default**: qwen3:4b spends thousands of tokens on that trace before it
    #: answers, which is the difference between a reply in seconds and one in
    #: minutes. Turn it on (``--think``) when you want the deeper reasoning and can
    #: wait. With it off the model answers directly, and any trace a runtime still
    #: emits is stripped before it reaches the transcript.
    think: bool = False
    #: Context window for the model. Kept modest on purpose: the standing character
    #: block is large, and a big window makes the runtime allocate more and prefill
    #: more on every turn. A small window with a bounded history keeps a turn fast.
    context: int = DEFAULT_REPLY_CONTEXT
    #: GPU offload and thread count for the in-process model; both CPU-friendly.
    gpu_layers: int = DEFAULT_GPU_LAYERS
    threads: int = DEFAULT_THREADS
    #: How long Ollama keeps the model resident between turns (its ``keep_alive``),
    #: so the next reply does not pay the model-load cost again.
    keep_alive: str = DEFAULT_KEEP_ALIVE

    # -- storage ----------------------------------------------------------
    db_path: Path | None = field(default_factory=default_db_path)
    persistent: bool = True
    #: How many rotated backups to keep; older ones are pruned so backups
    #: never grow without bound.
    backup_keep: int = 5

    # -- context budget ---------------------------------------------------
    #: How many recent messages form the direct context window. Kept small so a
    #: turn's prompt stays short: prefill of the prompt is a real part of the
    #: latency on a CPU.
    history_window: int = 8
    #: At most this many relevant memories are injected per request.
    memory_limit: int = 4
    #: A session is summarised once it holds more than this many messages.
    summary_threshold: int = 40
    #: Keep this many most recent summaries per session.
    summary_limit: int = 2
    #: Hard character budget for the assembled prompt. It must clear the standing
    #: character block (about 10,000 characters), or the builder would drop *every*
    #: recent turn and the conversation would lose its thread; what is left over is
    #: what the history may use.
    context_chars: int = 12000

    # -- emotion ----------------------------------------------------------
    #: When false, the dialogue emotion stays neutral and is never persisted.
    emotion_enabled: bool = True

    # -- character layers -------------------------------------------------
    #: When false, the *named* emotional state engine is off: no mood is chosen and
    #: no mood block is sent (the continuous tone above still applies).
    mood_enabled: bool = True
    #: When false, she never takes an initiative -- she only answers.
    initiative_enabled: bool = True
    #: When false, no anti-repetition guidance is sent and repetition is not
    #: measured. The rolling summary and the length hint are part of this layer.
    anti_repetition_enabled: bool = True
    #: How many of her own recent replies the anti-repetition engine compares against.
    repetition_window: int = 12

    def __post_init__(self) -> None:
        if not self.model.strip():
            raise ValueError("A model name is required.")
        if self.backend.strip().lower() not in BACKEND_NAMES:
            raise ValueError(
                f"backend must be one of {', '.join(BACKEND_NAMES)}."
            )
        if not self.base_url.strip():
            raise ValueError("An Ollama base URL is required.")
        if self.timeout <= 0:
            raise ValueError("timeout must be positive.")
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError("temperature must be in [0, 2].")
        if self.max_tokens < 1:
            raise ValueError("max_tokens must be at least 1.")
        if not 1 <= self.context <= MAX_CONTEXT:
            raise ValueError(f"context must be in [1, {MAX_CONTEXT}].")
        if self.history_window < 1:
            raise ValueError("history_window must be at least 1.")
        if self.memory_limit < 0:
            raise ValueError("memory_limit cannot be negative.")
        if self.summary_threshold < 1:
            raise ValueError("summary_threshold must be at least 1.")
        if self.context_chars < 500:
            raise ValueError("context_chars is too small to be useful.")
        if self.backup_keep < 0:
            raise ValueError("backup_keep cannot be negative.")
        if self.repetition_window < 1:
            raise ValueError("repetition_window must be at least 1.")

    @classmethod
    def from_env(cls, **overrides: object) -> CompanionConfig:
        """Build a config from the environment, then apply explicit overrides.

        Explicit arguments always win over the environment, which wins over the
        defaults -- so a caller can be precise while a user still gets their
        ``FAYD_NATASHA_*`` settings honoured.
        """
        env: dict[str, object] = {}
        model = os.environ.get(ENV_MODEL)
        if model:
            env["model"] = model
        backend = os.environ.get(ENV_BACKEND)
        if backend:
            env["backend"] = backend
        model_file = os.environ.get(ENV_MODEL_FILE)
        if model_file:
            env["model_file"] = Path(model_file).expanduser()
        url = os.environ.get(ENV_OLLAMA_URL)
        if url:
            env["base_url"] = url
        # The database path is resolved by the storage registry's default
        # factory (which honours the same environment variable), so a caller
        # cannot smuggle an unregistered path through ``from_env``.
        timeout = os.environ.get(ENV_TIMEOUT)
        if timeout:
            env["timeout"] = float(timeout)
        think = os.environ.get(ENV_THINK)
        if think:
            env["think"] = think.strip().lower() in {"1", "true", "yes", "on"}
        max_tokens = os.environ.get(ENV_MAX_TOKENS)
        if max_tokens:
            env["max_tokens"] = int(max_tokens)
        context = os.environ.get(ENV_CONTEXT)
        if context:
            env["context"] = int(context)
        threads = os.environ.get(ENV_THREADS)
        if threads:
            env["threads"] = int(threads)
        env.update({key: value for key, value in overrides.items() if value is not None})
        return cls(**env)  # type: ignore[arg-type]

    def with_overrides(self, **overrides: object) -> CompanionConfig:
        """A copy with ``overrides`` applied (``None`` values are ignored)."""
        return replace(self, **{k: v for k, v in overrides.items() if v is not None})  # type: ignore[arg-type]

    def describe(self) -> str:
        """A one-line, honest description of the connection and storage."""
        storage = str(self.db_path) if self.persistent else "in-memory (no lasting record)"
        if self.backend.strip().lower() == "ollama":
            where = f"{self.model} at {self.base_url}"
        else:
            where = f"{self.model} ({self.backend})"
        return f"{where}; storage: {storage}"


__all__ = [
    "BACKUP_DIRNAME",
    "DEFAULT_DB_FILENAME",
    "DEFAULT_MODEL",
    "DEFAULT_OLLAMA_URL",
    "ENV_BACKEND",
    "ENV_CONTEXT",
    "ENV_DB",
    "ENV_MAX_TOKENS",
    "ENV_MODEL",
    "ENV_MODEL_FILE",
    "ENV_OLLAMA_URL",
    "ENV_THINK",
    "ENV_THREADS",
    "ENV_TIMEOUT",
    "CompanionConfig",
    "backup_dir",
    "default_db_path",
]
