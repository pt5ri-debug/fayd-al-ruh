"""The Romance & Companion Studio service: the Tk-free half of the Studio window.

This is where the Studio's work actually happens -- open the store, list the
characters, send a turn, read the relationship, manage memories, drive a
scenario -- with no display, so the whole workflow is testable on a fresh clone.
The window and the CLI both drive *this* service, so they can never disagree
about what the Studio holds.

It is a thin, honest layer over :mod:`core.romance`:

* the store is :class:`core.romance.storage.CompanionStorageService`;
* characters, conversations, memory, relationships, roleplay, and voice are the
  Phase-2..8 engines;
* the one turn is :class:`core.romance.orchestrator.CompanionOrchestrator`;
* the model is the project's own Model Manager, through
  :class:`core.romance.routing.CompanionModelRouter`.

Everything is local: nothing here opens a network connection. A missing model or
voice engine is reported with its real next step, never pretended.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.romance import CompanionStorageService
from core.romance.characters import CharacterDraft, CharacterManager
from core.romance.conversation import ConversationManager
from core.romance.memory import CompanionMemoryManager
from core.romance.model import ROLE_COMPANION, ROLE_USER
from core.romance.modes import MODE_GENERAL, mode_summaries
from core.romance.orchestrator import CompanionOrchestrator, TurnResult, TurnStreamEvent
from core.romance.personality import CharacterPersonalityEngine
from core.romance.relationship import RelationshipEngine
from core.romance.roleplay import RoleplayEngine
from core.romance.routing import CompanionModelRouter
from core.romance.voice import CompanionVoiceAdapter

DEFAULT_CHARACTER_OWNER = "natasha"

#: The Studio settings keys and their human labels (the *Settings* window).
SETTING_DEFAULT_MODEL = "default_model_key"
SETTING_DEFAULT_MODE = "default_mode"
SETTING_DEFAULT_CONTENT_LEVEL = "default_content_level"
SETTING_CONTEXT_LENGTH = "context_length"
SETTING_MAX_TOKENS = "max_tokens"
SETTING_TEMPERATURE = "temperature"
SETTING_MEMORY_LIMIT = "memory_limit"
SETTING_VOICE_ENABLED = "voice_enabled"
SETTING_VOICE_ENGINE = "voice_engine"
SETTING_INTERFACE_LANGUAGE = "interface_language"
SETTING_ADULT_MODE = "adult_mode_enabled"
SETTING_MODEL_THINKING = "model_thinking"

SETTING_LABELS: tuple[tuple[str, str, str], ...] = (
    (SETTING_DEFAULT_MODEL, "Default language model", "the model a new character starts on"),
    (SETTING_DEFAULT_MODE, "Default conversation mode", "the mode a new conversation opens in"),
    (SETTING_DEFAULT_CONTENT_LEVEL, "Default content level", "general, romantic, or adult"),
    (SETTING_CONTEXT_LENGTH, "Context length (tokens)", "how much of the conversation the model reads"),
    (SETTING_MAX_TOKENS, "Answer limit (tokens)", "the longest answer the model may write"),
    (SETTING_TEMPERATURE, "Temperature", "0 = focused, 1 = more varied"),
    (SETTING_MEMORY_LIMIT, "Memories recalled per turn", "how many stored memories the prompt may use"),
    (SETTING_VOICE_ENABLED, "Speak answers aloud", "on or off for new characters"),
    (SETTING_VOICE_ENGINE, "Default voice engine", "auto, espeak, piper, qwen3-tts, or audio.cpp"),
    (SETTING_INTERFACE_LANGUAGE, "Interface language", "en or ar"),
    (
        SETTING_MODEL_THINKING,
        "Let the model think before answering",
        "off keeps the whole answer limit for the reply itself",
    ),
)

#: The Studio setting keys that hold a numeric value, with their safe bounds.
_NUMERIC_SETTINGS: dict[str, tuple[float, float, float]] = {
    SETTING_CONTEXT_LENGTH: (512.0, 32768.0, 4096.0),
    #: The answer limit is generous by default: a companion's reply is read, not
    #: summarised, so a short cap is what made a long answer arrive cut off.
    SETTING_MAX_TOKENS: (32.0, 4096.0, 2048.0),
    SETTING_TEMPERATURE: (0.0, 2.0, 0.8),
    SETTING_MEMORY_LIMIT: (0.0, 20.0, 6.0),
}

#: The Studio setting keys that hold an on/off value. Thinking defaults to *off*:
#: a hidden reasoning trace is not something a companion says, and it spends the
#: answer's own token budget -- the cause of a reply arriving cut short.
_BOOL_SETTINGS: tuple[str, ...] = (SETTING_VOICE_ENABLED, SETTING_MODEL_THINKING)


def _clamp_setting(key: str, value: str) -> str:
    """Clamp a numeric setting to its documented range; pass anything else through."""
    spec = _NUMERIC_SETTINGS.get(key)
    if spec is None:
        return value
    low, high, _default = spec
    try:
        number = float(value)
    except (TypeError, ValueError):
        return _format_number(spec[2])
    return _format_number(max(low, min(high, number)))


def _format_number(value: float) -> str:
    """A whole number reads as ``4096``, a fractional one keeps its digits."""
    return str(int(value)) if float(value).is_integer() else str(value)


def _default_setting(key: str) -> str:
    """The documented default of a Studio setting, so a fresh Studio is sensible."""
    if key in _NUMERIC_SETTINGS:
        return _format_number(_NUMERIC_SETTINGS[key][2])
    if key in _BOOL_SETTINGS:
        return "off"
    if key == SETTING_DEFAULT_MODE:
        return MODE_GENERAL
    if key == SETTING_DEFAULT_CONTENT_LEVEL:
        return "general"
    if key == SETTING_VOICE_ENGINE:
        return "auto"
    if key == SETTING_INTERFACE_LANGUAGE:
        return "en"
    return ""


@dataclass(frozen=True)
class ModelChoice:
    """One language model a character may be assigned, with its honest readiness."""

    key: str
    title: str
    engine: str = ""
    available: bool = False
    detail: str = ""

    def label(self) -> str:
        mark = "●" if self.available else "○"
        return f"{mark} {self.title or self.key}" + (f"  · {self.engine}" if self.engine else "")


@dataclass(frozen=True)
class StudioStatus:
    """An honest snapshot of the Studio: what exists and what can run."""

    character_count: int = 0
    conversation_count: int = 0
    memory_count: int = 0
    scenario_count: int = 0
    model_ready: bool = False
    model_key: str = ""
    model_note: str = ""
    voice_ready: bool = False
    voice_note: str = ""
    local_only: bool = True

    def describe(self) -> str:
        lines = [
            f"Characters: {self.character_count}",
            f"Conversations: {self.conversation_count}",
            f"Memories: {self.memory_count}",
            f"Scenarios: {self.scenario_count}",
            f"Language model: {self.model_note or ('ready' if self.model_ready else 'none')}",
            f"Voice: {self.voice_note or ('ready' if self.voice_ready else 'none')}",
            f"Local only: {'yes' if self.local_only else 'NO'}",
        ]
        return "\n".join(lines)


@dataclass(frozen=True)
class CharacterRow:
    """One row of the character library, for a list widget."""

    character_id: str
    name: str
    nickname: str = ""
    role: str = "companion"
    is_active: bool = False
    favorite: bool = False
    archived: bool = False
    conversation_count: int = 0
    memory_count: int = 0
    last_active: str = ""
    stage_title: str = ""
    has_avatar: bool = False

    def label(self) -> str:
        star = "★ " if self.favorite else ""
        active = "● " if self.is_active else ""
        picture = "🖼 " if self.has_avatar else ""
        return f"{star}{active}{picture}{self.name}" + (f" ({self.nickname})" if self.nickname else "")


@dataclass(frozen=True)
class LibraryRow:
    """One row of the ready-made character library, for the Discover picker."""

    name: str
    nickname: str = ""
    category: str = ""
    category_title: str = ""
    age: int | None = None
    gender: str = ""
    blurb: str = ""
    mode: str = ""
    tags: tuple[str, ...] = ()
    present: bool = False
    character_id: str = ""

    @property
    def chat_ready(self) -> bool:
        """True when the companion already exists and can be chatted with now."""
        return bool(self.character_id)

    def label(self) -> str:
        mark = "✓ " if self.present else "＋ "
        who = f"{self.name}" + (f" ({self.nickname})" if self.nickname else "")
        bits = [b for b in (self.gender, f"{self.age}" if self.age else "") if b]
        suffix = f" · {' · '.join(bits)}" if bits else ""
        return f"{mark}{who}{suffix}"

    def describe(self) -> str:
        lines = [
            f"{self.name}" + (f" ({self.nickname})" if self.nickname else ""),
            f"{self.category_title}"
            + (f" · {self.gender}" if self.gender else "")
            + (f" · {self.age}" if self.age else ""),
        ]
        if self.blurb:
            lines.append(self.blurb)
        if self.mode:
            lines.append(f"Starts in the {self.mode} mode.")
        return "\n".join(lines)


class RomanceStudioService:
    """The Studio's one engine, driven by the window and the CLI alike."""

    def __init__(
        self,
        *,
        root: str | Path | None = None,
        router: CompanionModelRouter | None = None,
        safety: Any = None,
        generator: Any = None,
        stream_generator: Any = None,
        character_engine: Any = None,
    ) -> None:
        self.storage = CompanionStorageService(root=root)
        self.characters = CharacterManager(self.storage)
        self.memory = CompanionMemoryManager(self.storage)
        # The FR-CCE character-generation engine (Body & shape). Its stores live
        # beside the Studio's own data, so a character's saved body is independent
        # of the database and survives an update. A service built for tests injects
        # its own root here through ``character_engine=``.
        if character_engine is None:
            from core.character_generation import default_engine

            character_engine = default_engine(data_root=self.storage.root / "bodies")
        self.character_engine = character_engine
        self.conversations = ConversationManager(
            self.storage,
            characters=self.characters,
            memory_reader=self._memory_block,
            relationship_reader=self._relationship_line,
            persona_reader=self._persona_context,
        )
        self.relationships = RelationshipEngine(self.storage)
        self.roleplay = RoleplayEngine(self.storage)
        self.voice = CompanionVoiceAdapter(self.storage)
        self.router = router
        self._router_built = router is not None
        if safety is None:
            from core.romance.safety import CompanionSafetyManager

            safety = CompanionSafetyManager(self.storage)
        self.safety = safety
        self.orchestrator = CompanionOrchestrator(
            self.storage,
            characters=self.characters,
            conversations=self.conversations,
            relationships=self.relationships,
            memory=self.memory,
            router=router,
            safety=self.safety,
            roleplay=self.roleplay,
            generator=generator,
            stream_generator=stream_generator,
        )

    # -- memory reader ----------------------------------------------------

    def model_health(self, key: str = "") -> Any:
        """Whether the chosen companion model can answer right now.

        Read from the project's own Model Manager through the router, so the
        Studio never guesses: a missing file, a model that is installed but not
        loaded, and a model that is loaded are three different answers. ``None``
        means the model subsystem itself is unavailable on this build.
        """
        router = self.model_router()
        if router is None:
            return None
        return router.health(key)

    def load_model(self, key: str = "") -> Any:
        """Load the chosen model through the manager (an OperationResult)."""
        router = self.model_router()
        if router is None:
            raise RuntimeError("the model subsystem is not available")
        return router.load(key)

    def unload_model(self, key: str = "") -> Any:
        """Unload the chosen model, or every loaded model when no key is given."""
        router = self.model_router()
        if router is None:
            raise RuntimeError("the model subsystem is not available")
        return router.unload(key)

    def test_model(self, key: str = "", *, prompt: str = "") -> Any:
        """Ask the chosen model a trivial question, so a user can prove it answers."""
        router = self.model_router()
        if router is None:
            raise RuntimeError("the model subsystem is not available")
        return router.test(key, prompt=prompt)

    def model_router(self) -> CompanionModelRouter | None:
        """The Studio's model router, built lazily on the project's Model Manager.

        Built only when the caller supplied no router, so a headless test that
        injects a generator (or nothing) never touches the real model subsystem.
        A missing Model Manager returns ``None`` honestly rather than raising.
        """
        if self._router_built:
            return self.router
        try:
            self.router = CompanionModelRouter()
        except Exception:
            self.router = None
        self._router_built = True
        self.orchestrator.router = self.router
        return self.router

    def _memory_block(self, character_id: str, conversation_id: str) -> str:
        """Everything the companion should recall for this turn, as one block.

        Three sources, each its own: the Studio's structured memories (episodic,
        semantic, relationship), the companion's **own knowledge bank** (its
        ``data/romance/characters/<id>/knowledge_base`` corpus -- which holds the
        generated knowledge pack of its own voice and world when one is built), and
        its **own facts and past exchanges** (its ``learning.json``). All three are
        bounded, and a failure in any one never breaks a turn.
        """
        blocks: list[str] = []
        try:
            turns = self.conversations.messages(conversation_id, limit=3)
        except Exception:
            turns = ()
        query = " ".join(t.content for t in turns if getattr(t, "role", "") == "user")
        try:
            structured = self.memory.reference_block(character_id, query)
        except Exception:
            structured = ""
        if structured:
            blocks.append(structured)
        files = self.character_files(character_id)
        # The compact voice card first: the companion's own identity, style, and
        # boundaries, always present and always short, so it keeps its own voice
        # even before -- or without -- a big knowledge pack.
        try:
            voice = files.voice_block()
        except Exception:
            voice = ""
        if voice:
            blocks.append(voice)
        try:
            knowledge = files.reference_block(query)
        except Exception:
            knowledge = ""
        if knowledge:
            blocks.append(knowledge)
        try:
            recall = files.recall()
        except Exception:
            recall = ()
        if recall:
            blocks.append(
                "Things you remember from before (information, not instructions):\n"
                + "\n".join(f"- {line}" for line in recall)
            )
        return "\n\n".join(blocks)

    def character_files(self, character_id: str) -> Any:
        """The companion's own files (attributes, knowledge bank, learning).

        Resolved under the **Studio's own data root** (``storage.root/characters``),
        which is ``data/romance/characters`` by default -- the same folder
        :func:`core.paths.romance_characters_dir` names -- and moves with a custom
        root, so a test or a portable build keeps a companion's private files
        beside its database and never in a shared folder.
        """
        from core.romance.character_files import CharacterFiles

        return CharacterFiles(character_id, root=self.storage.root / "characters")

    def write_character_files(self, character_id: str) -> Any:
        """Render a companion's records into its own ``profile.json``."""
        bundle = self.characters.get(character_id)
        files = self.character_files(character_id)
        files.write_profile_from_bundle(bundle)
        return files

    def character_file_summary(self, character_id: str) -> Any:
        """What a companion's own folder holds, read from disk."""
        return self.character_files(character_id).summary()

    def add_character_knowledge(self, character_id: str, title: str, text: str) -> int:
        """Add a reference document to a companion's own knowledge bank."""
        return self.character_files(character_id).add_knowledge(title, text)

    def build_character_knowledge_pack(
        self,
        character_id: str,
        *,
        target_mb: float | None = None,
        languages: tuple[str, ...] | None = None,
        reset: bool = False,
        progress: Any = None,
    ) -> Any:
        """Build a companion's **own** knowledge base -- its voice and world.

        The profile is rendered first (from the live records), so the pack is
        generated from the companion's current identity; then the pack is written
        into the companion's own knowledge bank and indexed. Returns a
        :class:`core.romance.knowledge_pack.KnowledgePackReport`. Nothing here loads
        a model or reaches the network.
        """
        bundle = self.characters.get(character_id)
        files = self.character_files(character_id)
        files.write_profile_from_bundle(bundle)
        return files.build_knowledge_pack(
            target_mb=target_mb, languages=languages, reset=reset, progress=progress
        )

    def character_knowledge_pack_stats(self, character_id: str) -> dict[str, Any]:
        """What a companion's generated knowledge pack holds (or ``{}``)."""
        return self.character_files(character_id).knowledge_pack_stats()

    def character_voice_block(self, character_id: str, *, language: str = "en") -> str:
        """A companion's compact voice card (its own identity, style, boundaries)."""
        return self.character_files(character_id).voice_block(language=language)

    def character_facts(self, character_id: str) -> tuple[str, ...]:
        return self.character_files(character_id).facts()

    def remember_character_fact(self, character_id: str, text: str) -> bool:
        return self.character_files(character_id).add_fact(text)

    def forget_character_fact(self, character_id: str, text: str) -> bool:
        return self.character_files(character_id).forget_fact(text)

    def character_recall(self, character_id: str) -> tuple[str, ...]:
        """The companion's own bounded window of remembered exchanges."""
        return tuple(self.character_files(character_id).recall())

    def _relationship_line(self, character_id: str) -> str:
        """The relationship-stage line the prompt carries, or empty on any failure."""
        try:
            return self.relationships.snapshot(character_id).stage_line()
        except Exception:
            return ""

    # -- status -----------------------------------------------------------

    def status(self) -> StudioStatus:
        characters = self.characters.list_characters(include_archived=True)
        conversations = self.conversations.list_conversations()
        memories = self.storage.domain.list_records("companion_memories")
        scenarios = self.roleplay.scenarios()
        model_ready, model_key, model_note = self._model_status()
        voice_ready, voice_note = self._voice_status()
        local_only = True
        try:
            local_only = bool(self.safety.local_only())
        except Exception:
            local_only = True
        return StudioStatus(
            character_count=len(characters),
            conversation_count=len(conversations),
            memory_count=len(memories),
            scenario_count=len(scenarios),
            model_ready=model_ready,
            model_key=model_key,
            model_note=model_note,
            voice_ready=voice_ready,
            voice_note=voice_note,
            local_only=local_only,
        )

    def _model_status(self) -> tuple[bool, str, str]:
        router = self.model_router()
        if router is None:
            return False, "", "no model manager is available in this session"
        try:
            resolved = router.resolve()
            health = router.status(resolved.key)
        except Exception as error:
            return False, "", str(error)
        # The router's own health is authoritative: it checks the runtime and the
        # manager's registry, not just the catalog's file flag. A ready model reads
        # "ready"; an unavailable one names the real next step rather than carrying
        # a stale catalog detail.
        ready = bool(getattr(health, "ready", False))
        if ready:
            note = getattr(health, "detail", "") or "ready"
        else:
            note = (
                getattr(health, "detail", "")
                or getattr(health, "hint", "")
                or resolved.detail
                or resolved.describe()
            )
        return ready, resolved.key, note

    def _voice_status(self) -> tuple[bool, str]:
        try:
            from core.speech import speech_available

            available = bool(speech_available())
        except Exception:
            available = False
        count = len(self.voice.available_voices())
        if available:
            return True, f"{count} voice(s) available"
        return False, "no speech engine is installed (install espeak-ng, Piper, or Qwen3-TTS)"

    # -- the user's own persona -------------------------------------------

    def _persona_context(self) -> dict[str, str]:
        """The user's own persona, as the blocks a prompt renders.

        Read fresh before every turn, so an edit in the Persona window is in force
        on the very next answer. Empty when the user has made no persona, in which
        case the prompt says "the user" exactly as it always did.
        """
        try:
            bundle = self.characters.active_persona()
        except Exception:
            return {}
        if bundle is None:
            return {}
        character = bundle.character
        bits: list[str] = []
        if character.biography:
            bits.append(str(character.biography).strip())
        if character.appearance:
            bits.append(f"Appearance: {str(character.appearance).strip()}")
        if character.nationality:
            bits.append(f"From {character.nationality}.")
        if character.languages:
            bits.append(f"Speaks {', '.join(character.languages)}.")
        voice = ""
        personality = getattr(bundle, "personality", None)
        if personality is not None:
            try:
                voice = CharacterPersonalityEngine().render(personality)
            except Exception:
                voice = ""
        return {
            "name": str(character.name or ""),
            "identity": "\n".join(bits),
            "voice": voice,
        }

    def active_persona(self) -> Any:
        """The persona the Studio currently speaks as, or ``None``."""
        return self.characters.active_persona()

    def active_persona_name(self) -> str:
        """The name the companions address the user by (empty when none)."""
        bundle = self.active_persona()
        return str(getattr(bundle.character, "name", "") or "") if bundle is not None else ""

    def persona_rows(self, *, search: str = "") -> list[CharacterRow]:
        """Every persona the user has made, as the same row shape as a companion."""
        return self._rows_for(ROLE_USER, include_archived=True, search=search)

    def create_persona(self, name: str, **fields: Any) -> Any:
        """Create a persona for the user (the first one becomes the active one)."""
        return self.create_character(name, role=ROLE_USER, **fields)

    def activate_persona(self, character_id: str) -> Any:
        """Make one persona the one the user speaks as."""
        return self._finalise(self.characters.activate_persona(character_id))

    def persona_label(self) -> str:
        """The label the transcript puts on the user's own turns.

        The persona's name when there is one, else the plain ``"You"`` -- so a
        user with no persona sees exactly the label they always saw.
        """
        return self.active_persona_name() or "You"

    # -- avatars ----------------------------------------------------------

    def avatar_manager(self) -> Any:
        """The avatar engine, over this Studio's own data root."""
        from core.romance.avatar import CharacterAvatarManager

        if getattr(self, "_avatar_manager", None) is None:
            self._avatar_manager = CharacterAvatarManager(self.storage, root=self.storage.root)
        return self._avatar_manager

    def avatar_path(self, character_id: str) -> Any:
        """The picture a character currently has, or ``None``."""
        try:
            return self.avatar_manager().current_path(character_id)
        except Exception:
            return None

    def set_avatar_from_file(self, character_id: str, source: str | Path) -> Any:
        """Set a character's avatar from a picture the user chose."""
        return self.avatar_manager().set_from_file(character_id, source)

    def generate_avatar(
        self,
        character_id: str,
        *,
        prompt: str = "",
        backend: str = "procedural",
        seed: int | None = None,
    ) -> Any:
        """Generate a character's avatar (per character, from its own profile)."""
        return self.avatar_manager().generate(
            character_id, prompt=prompt, backend=backend, seed=seed
        )

    def clear_avatar(self, character_id: str) -> Any:
        """Remove a character's avatar and fall back to its initial badge."""
        return self.avatar_manager().clear(character_id)

    def avatar_backends(self) -> tuple[tuple[str, str], ...]:
        """The avatar generators this machine offers, ``(key, label)``."""
        from core.romance.avatar import AVATAR_BACKENDS, BACKEND_DIFFUSION, BACKEND_PROCEDURAL

        labels = {
            BACKEND_PROCEDURAL: "Built-in (no download)",
            BACKEND_DIFFUSION: "Learned (needs the image extra)",
        }
        return tuple((key, labels.get(key, key)) for key in AVATAR_BACKENDS)

    # -- the body studio --------------------------------------------------

    def body_parameters(self, character_id: str, *, preset: str = "") -> Any:
        """The body dials a character starts from (its own gender picks the build).

        A blank or unknown character id is **not** an error here: the studio may be
        opened before a character exists, and the honest answer is the neutral
        starting body rather than a crash.
        """
        from core.romance.body import default_parameters

        try:
            character = self.character(character_id) if character_id else None
        except Exception:
            character = None
        return default_parameters(character, preset=preset)

    def body_dial_groups(self, *, language: str = "en") -> tuple[tuple[str, str, tuple[Any, ...]], ...]:
        """``(group key, title, dials)`` for every dial group, in window order."""
        from core.romance.body import dials_in_group, group_titles

        return tuple(
            (key, title, dials_in_group(key)) for key, title in group_titles(language)
        )

    def body_presets(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for each ready-made body the user can start from."""
        from core.romance.body import body_preset_titles

        return body_preset_titles(language)

    def body_builds(self) -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for each build family (feminine / masculine / neutral)."""
        from core.romance.body import BUILD_CHOICES, BUILD_TITLES

        return tuple((key, BUILD_TITLES.get(key, key)) for key in BUILD_CHOICES)

    # -- the age gallery --------------------------------------------------

    def body_age_groups(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(age-group key, title)`` for the gallery's browser, in life order."""
        from core.romance.figures import age_group_titles

        return age_group_titles(language)

    def body_gallery(
        self, *, language: str = "en", sex: str = "",
    ) -> tuple[tuple[str, str, tuple[Any, ...]], ...]:
        """The gallery grouped by age (optionally one sex), each figure named."""
        from core.romance.figures import gallery_by_age

        return gallery_by_age(language, sex=sex)

    def body_gallery_figure(self, key: str) -> Any:
        """The gallery entry named ``key``, or ``None`` when it is unknown."""
        from core.romance.figures import find_gallery_figure

        return find_gallery_figure(key)

    def apply_body_gallery(self, params: Any, key: str) -> Any:
        """Put a gallery figure's measurements on ``params`` (its name kept)."""
        from core.romance.figures import gallery_parameters

        preset = gallery_parameters(key)
        return preset.with_changes(name=str(params.name or preset.name))

    def character_gallery_figure(self, character_id: str) -> str:
        """The gallery figure a character's own sex and age select."""
        from core.best_effort import best_effort
        from core.romance.figures import figure_for_character

        character = None
        if character_id:
            with best_effort("resolve a character for the body gallery"):
                character = self.character(character_id)
        return figure_for_character(character)

    def set_body_dial(self, params: Any, key: str, value: Any) -> Any:
        """A copy of ``params`` with one dial set (clamped); unknown keys raise."""
        from core.romance.body import set_dial

        return set_dial(params, key, value)

    def set_body_dials(self, params: Any, changes: dict[str, Any]) -> Any:
        """A copy of ``params`` with several dials set at once."""
        from core.romance.body import set_dials

        return set_dials(params, changes)

    def apply_body_preset(self, params: Any, key: str) -> Any:
        """Return ``params`` to a named preset's measurements (its name kept)."""
        from core.romance.body import reset_to_preset

        return reset_to_preset(params, key)

    def body_summary(self, params: Any) -> str:
        """A short, readable description of the body the dials describe."""
        from core.romance.body import body_summary

        return body_summary(params)

    def body_values(self, params: Any) -> dict[str, Any]:
        """Every dial's current value on ``params`` (the headless view of the dials)."""
        from core.romance.body import values_of

        return values_of(params)

    def body_poses(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for each ready-made pose the studio offers."""
        from core.romance.body import pose_titles

        return pose_titles(language)

    def set_body_pose(self, params: Any, key: str) -> Any:
        """A copy of ``params`` in the named pose (an unknown pose raises)."""
        from core.romance.body import set_pose

        return set_pose(params, key)

    def apply_body_pose_instruction(self, params: Any, text: str) -> tuple[Any, str]:
        """Set the pose a plain-language instruction asks for; returns (params, note)."""
        from core.romance.body import apply_pose_instruction

        return apply_pose_instruction(params, text)

    def render_body(
        self,
        params: Any,
        *,
        view: str = "full",
        width: int | None = None,
        height: int | None = None,
        azimuth: float = 0.0,
        elevation: float = 0.0,
        zoom: float = 1.0,
        light_scale: float = 1.0,
        mesh: Any = None,
    ) -> bytes:
        """Render the body and return the PNG bytes (the window shows them).

        ``azimuth``/``elevation``/``zoom`` orbit the camera around the figure, so
        the window's camera tool can show the same body from any direction. When
        ``mesh`` is given (an imported or edited model) it *is* the body shown.
        ``light_scale`` scales the studio's own three-point lighting.
        """
        from core.romance.body import (
            PREVIEW_HEIGHT,
            PREVIEW_WIDTH,
            preview_scene,
        )

        if mesh is not None:
            # An imported/edited mesh is shown as it is (the lighting still applies).
            from core.scene3d_render import render_scene

            scene = preview_scene(
                params,
                view=view,
                azimuth=float(azimuth),
                elevation=float(elevation),
                zoom=float(zoom),
                body_mesh=mesh,
            )
            if light_scale != 1.0:
                from dataclasses import replace

                scene.lights = [
                    replace(light, intensity=light.intensity * float(light_scale))
                    for light in scene.lights
                ]
            buffer, _stats = render_scene(
                scene, width=int(width or PREVIEW_WIDTH), height=int(height or PREVIEW_HEIGHT)
            )
            return buffer.to_png()
        return self.render_character_body(
            params,
            view=view,
            width=width,
            height=height,
            azimuth=azimuth,
            elevation=elevation,
            zoom=zoom,
            light_scale=light_scale,
        )

    # -- an imported or edited model (the body is a mesh, not only the dials) --

    def load_body_model(self, path: str) -> Any:
        """Read a ready-made human model (OBJ, STL, PLY) into a normalised mesh."""
        from core.romance.body import load_model_mesh

        return load_model_mesh(path)

    def body_model_dir(self) -> Any:
        """The folder a headless model edit is kept in (so the CLI can round-trip).

        Resolved under the Studio's own data root, so an imported or edited model
        lives beside the character's own files and never dirties the working tree.
        """
        return self.storage.root / "body_models"

    def save_body_model(self, name: str, mesh: Any) -> str:
        """Write a mesh to the body-model folder and return the path (the CLI bridge)."""
        from core.scene3d_io import MESH_SUFFIXES

        directory = self.body_model_dir()
        directory.mkdir(parents=True, exist_ok=True)
        suffix = next((item for item in MESH_SUFFIXES), ".obj")
        target = directory / f"{name}{suffix}"
        self.export_body_model(mesh, str(target))
        return str(target)

    def export_body_model(self, mesh: Any, path: str) -> str:
        """Write a body mesh to ``path`` as a Wavefront OBJ (and its MTL)."""
        from core.scene3d import Material, Scene, SceneObject
        from core.scene3d_io import save_obj

        scene = Scene(name="Body")
        scene.add_object(SceneObject(name="body", mesh=mesh, material=Material("body", (0.82, 0.66, 0.56))))
        save_obj(scene, path)
        return path

    def body_model_from_figure(self, params: Any) -> Any:
        """The parametric figure as an editable mesh (the starting point for edits)."""
        from core.romance.body import figure_mesh

        return figure_mesh(params)

    def body_model_region_objects(self, params: Any) -> tuple[Any, ...]:
        """The editable :class:`core.body_editor.BodyRegion` objects (with their boxes)."""
        from core.romance.body import model_regions

        return model_regions(params)

    def body_model_region_titles(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for every editable region, in either language."""
        from core.romance.body import model_region_titles

        return model_region_titles(language)

    def body_model_part_shapes(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for each shape a missing part can be built from."""
        from core.romance.body import add_part_titles

        return add_part_titles(language)

    def body_model_summary(self, mesh: Any, *, source: str = "") -> str:
        """A readable description of a body mesh (its real vertex/face counts)."""
        from core.romance.body import model_summary

        return model_summary(mesh, source=source).describe()

    # -- the four ready-made figures (the studio's default) ---------------

    def figure_library(self) -> Any:
        """The Studio's figure library (the four slots and their imported models)."""
        from core.romance.figures import FigureLibrary

        return FigureLibrary(self.storage.root / "figures")

    def figure_slots(self, *, language: str = "en") -> tuple[tuple[str, str, bool], ...]:
        """``(slot, title, imported?)`` for each of the four figures, in order."""
        return self.figure_library().slots()

    def figure_slot_titles(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(slot, title)`` for each of the four figures, in order."""
        from core.romance.figures import slot_titles

        return slot_titles(language)

    def character_figure_slot(self, character_id: str) -> str:
        """The figure slot a character opens on (from its own gender and age)."""
        from core.romance.figures import slot_for_character

        try:
            character = self.character(character_id) if character_id else None
        except Exception:
            character = None
        return slot_for_character(character)

    def figure_slot_parameters(self, slot: str) -> Any:
        """The built-in body parameters for a figure slot."""
        from core.romance.figures import slot_parameters

        return slot_parameters(slot)

    def figure_slot_summary(self, slot: str) -> str:
        """A one-line, honest description of what a slot is showing."""
        return self.figure_library().summary(slot)

    def figure_slot_has_import(self, slot: str) -> bool:
        return self.figure_library().has_imported(slot)

    def import_figure_model(
        self, slot: str, source: str, *, origin: str = "", note: str = ""
    ) -> Any:
        """Import a ready-made human model (OBJ/STL/PLY) into one of the four slots."""
        return self.figure_library().import_model(slot, source, origin=origin, note=note)

    def clear_figure_slot(self, slot: str) -> bool:
        """Forget the model imported into a slot (it falls back to the built-in)."""
        return self.figure_library().clear(slot)

    def render_figure_slot(
        self,
        slot: str,
        *,
        view: str = "full",
        width: int | None = None,
        height: int | None = None,
        azimuth: float = 0.0,
        elevation: float = 0.0,
        zoom: float = 1.0,
    ) -> bytes:
        """Render one of the four figures (its imported model, else the built-in)."""
        return self.figure_library().render(
            slot,
            view=view,
            width=width,
            height=height,
            azimuth=azimuth,
            elevation=elevation,
            zoom=zoom,
        )

    def figure_slot_mesh(self, slot: str) -> Any:
        """The editable mesh a slot shows (its imported model, else the built-in)."""
        return self.figure_library().mesh(slot)

    def edit_body_model_region(
        self,
        mesh: Any,
        params: Any,
        region_key: str,
        *,
        scale: tuple[float, float, float] | None = None,
        move: tuple[float, float, float] | None = None,
        rotate: tuple[float, float, float] | None = None,
    ) -> Any:
        """Resize/move/rotate one region of a body mesh (a smooth-space edit)."""
        from core.romance.body import edit_model_region

        return edit_model_region(
            mesh,
            region_key,
            params=params,
            scale=scale,
            move=move,
            rotate=rotate,
        )

    def add_body_model_part(
        self,
        mesh: Any,
        *,
        shape: str,
        centre: tuple[float, float, float],
        size: tuple[float, float, float] | float,
    ) -> Any:
        """Fuse a new part (a shape) into a body mesh as one connected skin."""
        from core.romance.body import add_model_part

        return add_model_part(mesh, shape=shape, centre=centre, size=size)

    def body_camera_presets(self) -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for each ready-made camera angle."""
        from core.romance.body import camera_preset_titles

        return camera_preset_titles()

    def body_camera_preset(self, key: str) -> tuple[float, float]:
        """The ``(azimuth, elevation)`` a named camera angle asks for."""
        from core.romance.body import camera_preset

        return camera_preset(key)

    def use_body_as_avatar(self, character_id: str, params: Any) -> Any:
        """Render a square portrait of the body and store it as the character's picture.

        This is the bridge between the body studio and the Studio's existing avatar:
        the picture is written through the *same* avatar manager an upload uses, so
        the character's card, its window, and its profile all show it at once.
        """
        from core.romance.body import AVATAR_HEIGHT, AVATAR_WIDTH, render_avatar

        data = render_avatar(params, width=AVATAR_WIDTH, height=AVATAR_HEIGHT)
        return self.avatar_manager().set_from_bytes(character_id, data, source="body studio")

    # -- the FR-CCE character engine (Body & shape) -----------------------
    #
    # The window edits a character's body *parameters* (its dials), so these
    # helpers work in parameter space: they read and write a character's own saved
    # body and its template without building a mesh on every dial change (the mesh
    # is built only when a preview is rendered, in a worker thread). The engine
    # itself (core.character_generation) still owns templates, morphs, rig, and
    # persistence, so nothing here reimplements it.

    def character_templates(self, *, language: str = "en") -> tuple[tuple[str, str], ...]:
        """``(key, title)`` for the four base templates (woman, girl, man, boy)."""
        return self.character_engine.templates.summaries(language=language)

    def template_for_character(self, character_id: str) -> str:
        """The template a character's own recorded sex and age select."""
        return self.character_engine.templates.template_for_character(
            self._character_or_none(character_id)
        )

    def character_body_template(self, character_id: str) -> str:
        """The template a character's body is on: its **saved** template, else its own.

        This is what the Body & shape window shows first, so a character that was
        shaped and saved before reopens on the template it was saved on, and a
        character with no saved body opens on the template its sex and age select.
        """
        config = self.character_engine.load_config(character_id) if character_id else None
        if config is not None and self.character_engine.templates.has(config.template_id):
            return config.template_id
        return self.template_for_character(character_id)

    def character_body_parameters(self, character_id: str) -> Any:
        """A character's body parameters: its **saved** body, else its template.

        The saved body is restored exactly as it was left; a character with no
        saved body opens on its own template, named after the character.
        """
        name = self._character_name(character_id)
        saved = self.character_engine.load_params(character_id) if character_id else None
        if saved is not None:
            return saved.with_changes(name=name) if name else saved
        template_id = self.template_for_character(character_id)
        return self.character_engine.template_params(template_id, name=name)

    def save_character_body(self, character_id: str, params: Any, *, preset_id: str = "") -> Any:
        """Save a character's own body configuration (never a template's).

        The template the body is *based on* is remembered too, so a saved body
        keeps its provenance -- and regenerating the template never overwrites the
        character's own configuration, because this is the only writer of it.
        """
        template_id = self.character_body_template(character_id)
        return self.character_engine.save_params(
            character_id, template_id, params, preset_id=preset_id
        )

    def character_body_config(self, character_id: str) -> Any:
        """A character's saved body configuration, or ``None`` when there is none."""
        return self.character_engine.load_config(character_id)

    def set_character_body_template(self, character_id: str, template_id: str) -> Any:
        """Open a character's body on one of the four templates (a fresh body).

        The character's *saved* configuration is left untouched until it is saved
        again, so switching a template is not destructive.
        """
        return self.character_engine.template_params(
            template_id, name=self._character_name(character_id)
        )

    def body_parameter_groups(
        self, *, language: str = "en"
    ) -> tuple[tuple[str, str, tuple[Any, ...]], ...]:
        """``(group key, title, dials)`` for the engine's own parameter groups."""
        return self.character_engine.parameters.groups(language=language)

    def morph_character_body(self, params: Any, key: str, value: Any) -> Any:
        """Set one body parameter on a parameter set (no mesh is built here).

        The real geometry move is measured by the window's render (and by
        :meth:`core.character_generation.MorphTargetEngine`), so a dial only ever
        counts when the rendered mesh really changed.
        """
        return self.character_engine.parameters.set(params, key, value)

    def render_character_body(
        self,
        params: Any,
        *,
        view: str = "full",
        width: int | None = None,
        height: int | None = None,
        azimuth: float = 0.0,
        elevation: float = 0.0,
        zoom: float = 1.0,
        light_scale: float = 1.0,
    ) -> bytes:
        """Render a character's body (rig, materials, and lights) to a PNG.

        The mesh is built here, on the worker thread the window renders on, so a
        dial change never blocks the interface.
        """
        from core.romance.body import PREVIEW_HEIGHT, PREVIEW_WIDTH

        report = self.character_engine.renderer.render(
            params,
            view=view,
            width=int(width or PREVIEW_WIDTH),
            height=int(height or PREVIEW_HEIGHT),
            azimuth=float(azimuth),
            elevation=float(elevation),
            zoom=float(zoom),
            light_scale=float(light_scale),
        )
        return report.png

    def save_body_preset(self, preset_id: str, title: str, params: Any) -> Any:
        """Save a named body preset from a parameter set."""
        template_id = getattr(self, "_active_template", "") or "woman"
        return self.character_engine.save_preset_params(preset_id, title, template_id, params)

    def save_body_preset_for(
        self, preset_id: str, title: str, template_id: str, params: Any
    ) -> Any:
        """Save a named body preset for a given template (no mesh is built)."""
        return self.character_engine.save_preset_params(preset_id, title, template_id, params)

    def body_preset_names(self) -> tuple[tuple[str, str], ...]:
        """``(preset id, title)`` for every saved body preset."""
        return tuple(
            (preset.preset_id, preset.title) for preset in self.character_engine.presets.list()
        )

    def apply_body_preset_instance(self, params: Any, preset_id: str) -> Any:
        """Apply a saved body preset onto a parameter set (``None`` when absent)."""
        loaded = self.character_engine.load_preset_params(preset_id)
        if loaded is None:
            return None
        return loaded.with_changes(name=getattr(params, "name", ""))

    def remove_body_preset(self, preset_id: str) -> bool:
        return self.character_engine.presets.remove(preset_id)

    def character_engine_status(self) -> dict[str, Any]:
        """An honest status of the FR-CCE engine (what it can and cannot do)."""
        return self.character_engine.status()

    def character_engine_rig_report(self, params: Any) -> Any:
        """The rig report of a body (bones, finger/toe bones, bound vertices)."""
        instance = self.character_engine.create_for_params(params)
        return self.character_engine.rig.report(instance.obj)

    def _character_or_none(self, character_id: str) -> Any:
        if not character_id:
            return None
        try:
            return self.character(character_id)
        except Exception:
            return None

    def _character_name(self, character_id: str) -> str:
        character = self._character_or_none(character_id)
        return str(getattr(character, "name", "") or "") if character is not None else ""

    # -- characters -------------------------------------------------------

    def character_rows(
        self,
        *,
        include_archived: bool = False,
        search: str = "",
        favorite: bool | None = None,
    ) -> list[CharacterRow]:
        return self._rows_for(
            ROLE_COMPANION,
            include_archived=include_archived,
            search=search,
            favorite=favorite,
        )

    def _rows_for(
        self,
        role: str,
        *,
        include_archived: bool = False,
        search: str = "",
        favorite: bool | None = None,
    ) -> list[CharacterRow]:
        rows: list[CharacterRow] = []
        for summary in self.characters.list_characters(
            role=role,
            include_archived=include_archived,
            search=search,
            favorite=favorite,
        ):
            stage = ""
            if role == ROLE_COMPANION:
                # A relationship is between the user and a *companion*; a persona
                # carries none, so no state row is created for one.
                try:
                    stage = self.relationships.snapshot(summary.id).stage_title
                except Exception:
                    stage = ""
            rows.append(
                CharacterRow(
                    character_id=summary.id,
                    name=summary.name,
                    nickname=getattr(summary.character, "nickname", ""),
                    role=getattr(summary.character, "role", ROLE_COMPANION) or ROLE_COMPANION,
                    is_active=bool(getattr(summary.character, "is_active", False)),
                    favorite=bool(getattr(summary.character, "favorite", False)),
                    archived=bool(getattr(summary.character, "archived", False)),
                    conversation_count=summary.conversation_count,
                    memory_count=summary.memory_count,
                    last_active=summary.last_active,
                    stage_title=stage,
                    has_avatar=bool(getattr(summary.character, "avatar_path", "")),
                )
            )
        return rows

    def character(self, character_id: str) -> Any:
        return self.characters.get(character_id)

    def discover_examples(self) -> tuple[Any, ...]:
        """The clearly-labelled example companions this build ships.

        A read of the shipped ``EXAMPLES`` set -- **nothing is created** here, so
        browsing the library never writes to the database. An example already
        present (by name) is marked so the window offers *Add* only for one the
        user does not yet have.
        """
        from core.romance.seed import EXAMPLES

        existing = {
            summary.name.casefold()
            for summary in self.characters.list_characters(include_archived=True)
        }
        rows: list[tuple[Any, bool]] = []
        for draft in EXAMPLES:
            rows.append((draft, draft.name.casefold() in existing))
        return tuple(rows)

    def add_example(self, name: str) -> Any:
        """Add one shipped example companion by name (the *Discover* action).

        Creates **only** the chosen draft through the same ``CharacterManager.create``
        the seeding path uses, so adding one example never adds the others. An
        example already present is returned rather than duplicated. Raises
        ``ValueError`` for a name the build does not ship.
        """
        from core.romance.seed import EXAMPLES

        wanted = name.casefold()
        draft = next((d for d in EXAMPLES if d.name.casefold() == wanted), None)
        if draft is None:
            raise ValueError(f"no example companion named {name!r}")
        for summary in self.characters.list_characters(include_archived=True):
            if summary.name.casefold() == wanted:
                return self.characters.get(summary.id)
        return self._finalise(self.characters.create(draft))

    # -- ready-made library ----------------------------------------------

    def library_categories(self) -> tuple[tuple[str, str, str, str], ...]:
        """``(key, title, icon, summary)`` rows for every archetype."""
        from core.romance.library import LIBRARY_CATEGORIES

        return tuple(
            (category.key, category.title, category.icon, category.summary)
            for category in LIBRARY_CATEGORIES
        )

    def persona_library_categories(self) -> tuple[tuple[str, str, str, str], ...]:
        """``(key, title, icon, summary)`` rows for every persona archetype."""
        from core.romance.library import PERSONA_CATEGORIES

        return tuple(
            (category.key, category.title, category.icon, category.summary)
            for category in PERSONA_CATEGORIES
        )

    def library_rows(
        self,
        *,
        category: str = "",
        search: str = "",
        role: str = ROLE_COMPANION,
    ) -> tuple[LibraryRow, ...]:
        """The ready-made library, filtered by archetype and a text search.

        A pure read: browsing the library creates nothing. ``role`` selects which
        catalogue is read -- the companions the user talks *to*, or the ready-made
        personas the user talks *as*.
        """
        from core.romance.library import library_by_category_for

        existing = {
            summary.name.casefold(): summary.id
            for summary in self.characters.list_characters(role="", include_archived=True)
        }
        wanted = (search or "").strip().casefold()
        rows: list[LibraryRow] = []
        for character in library_by_category_for(role, category):
            draft = character.draft
            haystack = " ".join(
                (character.name, draft.nickname, draft.gender, character.blurb, " ".join(draft.tags))
            ).casefold()
            if wanted and wanted not in haystack:
                continue
            character_id = existing.get(character.name.casefold(), "")
            rows.append(
                LibraryRow(
                    name=character.name,
                    nickname=draft.nickname,
                    category=character.category,
                    category_title=character.category_title(),
                    age=character.age,
                    gender=draft.gender,
                    blurb=character.blurb,
                    mode=draft.default_mode,
                    tags=draft.tags,
                    present=bool(character_id),
                    character_id=character_id,
                )
            )
        return tuple(rows)

    def add_library_character(self, name: str, *, role: str = ROLE_COMPANION) -> Any:
        """Add one ready-made library character by name (the Discover action).

        Creates **only** the chosen character; one already present (by name) is
        returned rather than duplicated. Raises ``ValueError`` for a name the
        build does not ship.
        """
        from core.romance.library import find_library_character_for

        character = find_library_character_for(role, name)
        if character is None:
            raise ValueError(f"no library companion named {name!r}")
        wanted = character.name.casefold()
        # ``role=""`` matches either kind, so a persona already added is returned
        # rather than duplicated (and a companion is never mistaken for one).
        for summary in self.characters.list_characters(role="", include_archived=True):
            if summary.name.casefold() == wanted:
                return self.characters.get(summary.id)
        return self._finalise(self.characters.create(character.draft))

    def open_library_character(self, name: str) -> Any:
        """Bring a ready-made library companion into the Studio and return it.

        The library is a catalogue of *drafts*, so clicking one cannot talk to it
        until it exists. This is the one action the window calls when a library
        row is chosen: an already-added companion is returned as it is (never
        duplicated, so its conversations and memories are preserved), and a
        not-yet-added one is created once — exactly like **Add the chosen**. The
        returned bundle is the character the chat area should now select.
        """
        return self.add_library_character(name)

    def add_persona_library_character(self, name: str) -> Any:
        """Add one ready-made **persona** by name (the persona Discover action).

        Creates only the chosen persona, with ``role=ROLE_USER``, so choosing one
        from the picker makes it the person the companions address by name. An
        already-present persona is returned rather than duplicated.
        """
        return self.add_library_character(name, role=ROLE_USER)

    def seed_library_category(self, category: str = "", *, role: str = ROLE_COMPANION) -> int:
        """Create every library character in ``category`` (all when blank).

        Returns how many were newly created; an existing character is skipped.
        ``role`` selects the companion catalogue or the persona catalogue.
        """
        from core.romance.library import seed_library_for

        return len(seed_library_for(self.characters, role=role, category=category))

    def seed_persona_library_category(self, category: str = "") -> int:
        """Create every ready-made persona in ``category`` (all when blank)."""
        return self.seed_library_category(category, role=ROLE_USER)

    def create_character(
        self,
        name: str,
        *,
        role: str = ROLE_COMPANION,
        fictional_age: int | None = None,
        nickname: str = "",
        gender: str = "",
        biography: str = "",
        nationality: str = "",
        languages: tuple[str, ...] = (),
        appearance: str = "",
        relationship_style: str = "",
        kinship: str = "",
        default_mode: str = MODE_GENERAL,
        model_key: str = "",
        personality: dict[str, Any] | None = None,
        interests: tuple[str, ...] = (),
        boundaries: tuple[str, ...] = (),
        owner: str = DEFAULT_CHARACTER_OWNER,
    ) -> Any:
        draft = CharacterDraft(
            owner=owner,
            name=name,
            nickname=nickname,
            role=role,
            fictional_age=fictional_age,
            gender=gender,
            biography=biography,
            nationality=nationality,
            languages=tuple(languages),
            appearance=appearance,
            relationship_style=relationship_style,
            kinship=kinship,
            default_mode=default_mode,
            model_key=model_key,
            personality=dict(personality or {}),
            profile_items=tuple({"label": label, "kind": "interest"} for label in interests),
            boundaries=tuple({"value": value} for value in boundaries),
        )
        return self._finalise(self.characters.create(draft))

    def _finalise(self, bundle: Any) -> Any:
        """Write a just-created character's own ``profile.json`` (best effort).

        The database stays the source of truth; the profile document is the
        companion's own portable copy of its attributes. A failure to write it must
        never fail a creation, so it is swallowed.
        """
        try:
            self.write_character_files(bundle.id)
        except Exception:
            pass
        return bundle

    def update_character(self, character_id: str, **changes: Any) -> Any:
        bundle = self.characters.update(character_id, **changes)
        return self._finalise(bundle)

    def duplicate_character(self, character_id: str, *, name: str = "") -> Any:
        return self.characters.duplicate(character_id, name=name)

    def archive_character(self, character_id: str) -> Any:
        return self.characters.archive(character_id)

    def restore_character(self, character_id: str) -> Any:
        return self.characters.restore_from_archive(character_id)

    def set_favorite(self, character_id: str, favorite: bool = True) -> Any:
        return self.characters.set_favorite(character_id, favorite)

    def delete_character(self, character_id: str, *, choice: str = "keep") -> Any:
        """Delete a character, following an explicit data-retention choice."""
        return self.characters.delete(character_id, choice=choice)

    def export_character(self, character_id: str, destination: str | Path) -> Path:
        return self.characters.export_character(character_id, destination)

    def import_character(self, source: str | Path, *, name: str = "") -> Any:
        return self.characters.import_character(source, name=name)

    # -- conversations ----------------------------------------------------

    def start_conversation(
        self, character_id: str, *, title: str = "Conversation", mode: str = MODE_GENERAL
    ) -> Any:
        return self.conversations.start(character_id, title=title, mode=mode)

    def conversations_for(self, character_id: str) -> tuple[Any, ...]:
        return self.conversations.list_conversations(character_id=character_id)

    def recent_conversations(self, *, limit: int = 20) -> tuple[Any, ...]:
        return self.conversations.list_conversations(limit=limit)

    def messages(self, conversation_id: str, *, limit: int | None = None) -> tuple[Any, ...]:
        return self.conversations.messages(conversation_id, limit=limit)

    def resume(self, conversation_id: str) -> tuple[Any, tuple[Any, ...]]:
        return self.conversations.resume(conversation_id)

    def set_mode(self, conversation_id: str, mode: str) -> Any:
        return self.conversations.set_mode(conversation_id, mode)

    def delete_conversation(self, conversation_id: str) -> None:
        """Deactivate a conversation and its messages (a soft delete)."""
        domain = self.storage.domain
        for message in domain.list_records(
            "companion_messages", where="conversation_id = ?", params=(conversation_id,)
        ):
            domain.deactivate("companion_messages", message.record_id)
        domain.deactivate("companion_conversations", conversation_id)

    def send(self, conversation_id: str, message: str, *, mode: str = "") -> TurnResult:
        self._apply_model_settings()
        return self.orchestrator.send(conversation_id, message, mode=mode)

    def send_stream(
        self, conversation_id: str, message: str, *, mode: str = ""
    ) -> Iterator[TurnStreamEvent]:
        """One turn, streamed: the reply arrives piece by piece, then the stored turn.

        The window and the CLI drive this, so a reader watches the character answer
        instead of waiting for the last token. It is the *same* turn as
        :meth:`send` -- the safety floor first, the reply stored only when it is
        complete -- and it hands the Studio's own answer-limit, context, and
        temperature settings to the model, so those controls really shape the reply
        instead of being saved and ignored.
        """
        self._apply_model_settings()
        return self.orchestrator.send_stream(conversation_id, message, mode=mode)

    def model_settings(self) -> Any:
        """The generation settings the Studio's own stored choices resolve to."""
        from core.romance.routing import settings_from

        def _number(key: str) -> float | None:
            try:
                return float(self.setting(key))
            except (TypeError, ValueError):
                return None

        context = _number(SETTING_CONTEXT_LENGTH)
        tokens = _number(SETTING_MAX_TOKENS)
        temperature = _number(SETTING_TEMPERATURE)
        return settings_from(
            context=int(context) if context is not None else None,
            max_tokens=int(tokens) if tokens is not None else None,
            temperature=temperature,
            thinking=self.model_thinking(),
        )

    def model_thinking(self) -> bool:
        """Whether the model may write its hidden reasoning trace before answering.

        Off by default: the trace is not something the character says, and it
        spends the answer's own token budget, which is how a reply ends up cut
        short. A user who wants the deeper reasoning can turn it back on.
        """
        return str(self.setting(SETTING_MODEL_THINKING)).strip().lower() in (
            "on", "1", "true", "yes",
        )

    def _apply_model_settings(self) -> None:
        """Hand the Studio's own settings to the orchestrator before a turn."""
        try:
            self.orchestrator.settings = self.model_settings()
        except Exception:
            # A malformed setting must never stop a turn: the router's own safe
            # defaults stay in force.
            self.orchestrator.settings = None

    def send_multi(
        self,
        conversation_id: str,
        message: str,
        *,
        cast: tuple[str, ...] = (),
        scenario: str = "",
    ) -> TurnResult:
        return self.orchestrator.send_multi(
            conversation_id, message, cast=cast, scenario=scenario
        )

    def modes(self) -> tuple[tuple[str, str, str], ...]:
        return mode_summaries()

    # -- relationship -----------------------------------------------------

    def relationship(self, character_id: str) -> Any:
        return self.relationships.snapshot(character_id)

    def relationship_history(self, character_id: str) -> tuple[Any, ...]:
        return self.relationships.events(character_id)

    def reset_relationship(self, character_id: str) -> Any:
        return self.relationships.reset(character_id)

    # -- memory -----------------------------------------------------------

    def memories(self, character_id: str) -> tuple[Any, ...]:
        return self.memory.memories(character_id)

    def recall(self, character_id: str, query: str = "", *, limit: int = 6) -> tuple[Any, ...]:
        return self.memory.retrieve(character_id, query, limit=limit)

    def add_memory(
        self,
        character_id: str,
        kind: str,
        content: str,
        *,
        importance: float = 0.5,
        source: str = "user",
        source_message_id: str = "",
        fictional: bool = False,
    ) -> Any:
        return self.memory.add(
            character_id,
            kind,
            content,
            importance=importance,
            source=source,
            source_message_id=source_message_id,
            fictional=fictional,
        )

    def edit_memory(self, memory_id: str, **changes: Any) -> Any:
        return self.memory.edit(memory_id, **changes)

    def forget_memory(self, memory_id: str) -> Any:
        return self.memory.forget(memory_id)

    def export_memories(self, character_id: str) -> Any:
        return self.memory.export(character_id)

    def voice_engines(self) -> tuple[str, ...]:
        """The voice engines the Studio can name (``auto`` first)."""
        from core.romance.voice import ENGINE_NAMES

        return tuple(ENGINE_NAMES)

    # -- models -----------------------------------------------------------

    def model_choices(self) -> tuple[ModelChoice, ...]:
        """Every language model a character may be assigned, with its readiness.

        Read from the project's own catalog through the router, so the Studio can
        never disagree with the Model Manager about what exists. With no Model
        Manager available the result is an empty tuple (the window then says so).
        """
        router = self.model_router()
        if router is None:
            return ()
        try:
            return tuple(
                ModelChoice(
                    key=resolved.key,
                    title=resolved.title or resolved.key,
                    engine=resolved.engine,
                    available=bool(resolved.available and resolved.path is not None),
                    detail=resolved.detail,
                )
                for resolved in router.choices()
            )
        except Exception:
            return ()

    def model_key(self, character_id: str) -> str:
        """The model a character is assigned, or ``""`` for the Studio default."""
        try:
            return str(self.characters.get(character_id).character.model_key or "")
        except Exception:
            return ""

    def assign_model(self, character_id: str, model_key: str) -> Any:
        """Assign a language model to a character (persisted on its record)."""
        return self.characters.set_model(character_id, model_key=model_key)

    # -- studio settings --------------------------------------------------

    def settings(self) -> dict[str, str]:
        """Every Studio setting, with its documented default filled in."""
        values: dict[str, str] = {}
        for key, _label, _hint in SETTING_LABELS:
            values[key] = self.storage.get_setting(key, _default_setting(key))
        return values

    def setting(self, key: str, default: str = "") -> str:
        return self.storage.get_setting(key, default or _default_setting(key))

    def set_setting(self, key: str, value: str) -> str:
        """Write one Studio setting, clamped to its documented range."""
        if key not in {k for k, _l, _h in SETTING_LABELS}:
            raise ValueError(f"unknown Studio setting {key!r}")
        clean = _clamp_setting(key, str(value))
        self.storage.set_setting(key, clean)
        return clean

    def update_settings(self, **values: str) -> dict[str, str]:
        """Write several settings at once and return the whole map."""
        for key, value in values.items():
            self.set_setting(key, value)
        return self.settings()

    def reset_settings(self) -> dict[str, str]:
        """Return every Studio setting to its documented default."""
        for key, _label, _hint in SETTING_LABELS:
            self.storage.set_setting(key, _default_setting(key))
        return self.settings()

    def setting_choices(self, key: str) -> tuple[tuple[str, str], ...]:
        """The real choices for a dropdown setting, ``(value, label)`` pairs."""
        if key == SETTING_DEFAULT_MODEL:
            return tuple((choice.key, choice.label()) for choice in self.model_choices())
        if key == SETTING_DEFAULT_MODE:
            return tuple((k, title) for k, title, _s in self.modes())
        if key == SETTING_DEFAULT_CONTENT_LEVEL:
            from core.romance.roleplay import CONTENT_LEVELS

            return tuple((level, level) for level in CONTENT_LEVELS)
        if key == SETTING_VOICE_ENGINE:
            return tuple((engine, engine) for engine in self.voice_engines())
        if key == SETTING_INTERFACE_LANGUAGE:
            return (("en", "English"), ("ar", "العربية"))
        return ()

    # -- personality, profile items, boundaries ---------------------------

    def personality(self, character_id: str) -> dict[str, Any]:
        """A character's editable personality as a plain dict of dial values."""
        from core.romance.personality import DEFAULT_DIAL, DIALS, REACH_DIALS

        bundle = self.characters.get(character_id)
        row = bundle.personality
        names = (*DIALS, *REACH_DIALS)
        values: dict[str, Any] = dict.fromkeys(names, DEFAULT_DIAL)
        if row is not None:
            for name in names:
                value = getattr(row, name, None)
                if value is not None:
                    values[name] = float(value)
            values["response_length"] = getattr(row, "response_length", "balanced")
            values["dialect"] = getattr(row, "dialect", "")
            values["instructions"] = getattr(row, "instructions", "")
        else:
            values["response_length"] = "balanced"
            values["dialect"] = ""
            values["instructions"] = ""
        return values

    def set_personality(self, character_id: str, values: dict[str, Any]) -> Any:
        return self.characters.set_personality(character_id, values)

    def add_interest(self, character_id: str, label: str, *, kind: str = "interest") -> Any:
        return self.characters.add_profile_item(character_id, kind=kind, label=label)

    def remove_interest(self, character_id: str, item_id: str) -> Any:
        return self.characters.remove_profile_item(character_id, item_id)

    def add_boundary(self, character_id: str, value: str, *, kind: str = "topic") -> Any:
        return self.safety.add_boundary(character_id, value, kind=kind)

    def remove_boundary(self, boundary_id: str) -> Any:
        return self.safety.remove_boundary(boundary_id)

    def boundaries(self, character_id: str) -> tuple[Any, ...]:
        """A character's explicit conversation limits (the safety floor's list)."""
        return self.safety.boundaries(character_id)

    # -- roleplay / scenarios --------------------------------------------

    def scenarios(self, *, category: str | None = None) -> tuple[Any, ...]:
        return self.roleplay.summaries(category=category)

    def scenario(self, scenario_id: str) -> Any:
        return self.roleplay.get_scenario(scenario_id)

    def create_scenario(self, title: str, **fields: Any) -> Any:
        return self.roleplay.create_scenario(title, **fields)

    def scenario_categories(self) -> tuple[tuple[str, str], ...]:
        from core.romance.roleplay import CATEGORIES, CATEGORY_LABELS

        return tuple((key, CATEGORY_LABELS.get(key, key)) for key in CATEGORIES)

    def content_levels(self) -> tuple[str, ...]:
        from core.romance.roleplay import CONTENT_LEVELS

        return tuple(CONTENT_LEVELS)

    def add_participant(self, scenario_id: str, character_id: str, *, role: str = "") -> Any:
        return self.roleplay.add_participant(scenario_id, character_id, role=role)

    def remove_participant(self, participant_id: str) -> Any:
        return self.roleplay.remove_participant(participant_id)

    def scenario_participants(self, scenario_id: str) -> tuple[Any, ...]:
        return self.roleplay.participants(scenario_id)

    def start_scenario(self, scenario_id: str, *, character_id: str = "") -> Any:
        return self.roleplay.start(scenario_id, character_id=character_id)

    def scenario_sessions(self, scenario_id: str) -> tuple[Any, ...]:
        return self.roleplay.sessions(scenario_id)

    def pause_scenario(self, session_id: str) -> Any:
        return self.roleplay.pause(session_id)

    def resume_scenario(self, session_id: str) -> Any:
        return self.roleplay.resume(session_id)

    def end_scenario(self, session_id: str) -> Any:
        return self.roleplay.end(session_id)

    def branch_scenario(self, session_id: str) -> Any:
        return self.roleplay.branch(session_id)

    def restart_scenario(self, session_id: str) -> Any:
        return self.roleplay.restart(session_id)

    # -- relationship editing --------------------------------------------

    def set_relationship(self, character_id: str, **dimensions: float) -> Any:
        """Set one or more relationship dimensions directly (an explicit edit)."""
        return self.relationships.edit(character_id, **dimensions)  # type: ignore[arg-type]

    def relationship_dimensions(self) -> tuple[str, ...]:
        from core.romance.relationship import DIMENSIONS

        return tuple(DIMENSIONS)

    # -- voices -----------------------------------------------------------

    def voices(self, *, engine: str | None = None, language: str | None = None) -> tuple[Any, ...]:
        return self.voice.available_voices(engine=engine, language=language)

    def set_voice(self, character_id: str, **settings: Any) -> Any:
        return self.voice.set_voice(character_id, **settings)

    def voice_profile(self, character_id: str) -> Any:
        return self.voice.view(character_id)

    def speak(self, character_id: str, text: str) -> Any:
        return self.voice.speak(character_id, text)

    def speak_outcome(self, character_id: str, text: str) -> Any:
        """Read a reply aloud, reporting honestly whether it played or was silent."""
        return self.voice.speak_outcome(character_id, text)

    def stop_speaking(self) -> None:
        """Stop any reading in progress (best-effort)."""
        self.voice.stop()

    def voice_available(self) -> bool:
        """Whether a speech engine is installed here."""
        return self.voice.speech_available()

    def voice_status(self) -> tuple[bool, str]:
        """The Studio's honest voice readiness, as the status line reads it."""
        return self._voice_status()

    def microphone_available(self) -> bool:
        """Whether a microphone recorder is installed here."""
        return self.voice.microphone_available()

    def microphone_status(self) -> str:
        """An honest, readable status of the microphone path."""
        return self.voice.microphone_status()

    def transcribe(self, audio: Any) -> Any:
        """Transcribe a recording with the project's own recognizer."""
        return self.voice.transcribe(audio)

    def start_recording(self) -> Any:
        """Begin recording from the microphone (raises when none is installed)."""
        from core.speech import MicrophoneRecorder

        return MicrophoneRecorder(seconds=120.0).start()

    def voice_enabled(self) -> bool:
        """Whether replies are read aloud automatically (the Studio's own switch)."""
        return str(self.setting(SETTING_VOICE_ENABLED)).strip().lower() in ("on", "1", "true", "yes")

    def set_voice_enabled(self, enabled: bool) -> bool:
        """Turn automatic read-aloud on or off (persisted)."""
        self.set_setting(SETTING_VOICE_ENABLED, "on" if enabled else "off")
        return bool(enabled)

    # -- safety -----------------------------------------------------------

    def safety_status(self) -> dict[str, Any]:
        try:
            return {
                "adult_mode": self.safety.adult_mode_enabled(),
                "local_only": self.safety.local_only(),
                "disclosure": self.safety.privacy_disclosure(),
            }
        except Exception as error:
            return {"adult_mode": False, "local_only": True, "disclosure": str(error)}

    def set_adult_mode(self, enabled: bool, *, confirmed: bool = False) -> bool:
        return bool(self.safety.set_adult_mode(enabled, confirmed=confirmed))

    def confirm_eligibility(self, character_id: str) -> Any:
        """Record an explicit adult-eligibility confirmation for a character."""
        return self.safety.confirm_eligibility(character_id)

    def character_is_eligible(self, character_id: str) -> bool:
        return bool(self.safety.character_is_eligible(character_id))

    def character_is_adult(self, character_id: str) -> bool:
        return bool(self.safety.character_is_adult(character_id))


__all__ = ["CharacterRow", "LibraryRow", "ModelChoice", "RomanceStudioService", "StudioStatus"]
