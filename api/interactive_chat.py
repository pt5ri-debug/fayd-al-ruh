"""The owner-scoped interactive conversation surface for the React workspace.

R8-A0.10.01 makes the workspace *interactive*: a message typed in React is
answered by the real Python conversation engine, the answer returns to the
transcript, a follow-up keeps the conversation context, and selecting another
character changes who answers the next turn.

The boundary is deliberately narrow and stays inside the existing application:

* the operations are the DA-03 chat/character names (``chat.new_session``,
  ``chat.send_message``, ``chat.get_session``, ``chat.list_sessions``,
  ``characters.list_available``, ``characters.select``, ``characters.runtime``,
  ``characters.detail``, ``characters.remember``) plus the grounded
  ``knowledge.ask`` answer (R8-A0.10.02). The answer is a cited conversation
  turn, never a raw corpus search, so the owner's D-C exclusion of
  ``knowledge.search`` is unchanged;
* the caller is authenticated by an **HttpOnly session cookie** minted by this
  loopback server -- React never sees a token, a bearer header, or an owner id;
* the owner is fixed server-side to the project model's owner. A request cannot
  name an actor, an owner, or a profile, and there is no owner-selection field;
* a private owner (Natasha) is listed as unavailable and refused before any
  service is built, so the shared workspace cannot open her records;
* a missing model, runtime, or character is an honest error with the real next
  step, never a fabricated answer;
* the engine is the project's own :class:`gui.service.ChatService`, so this is
  the same assistant, learner, retrieval, character wrapper, and conversation
  memory every other surface uses. No second AI, store, or model manager exists
  here.

The module imports no Tk and loads no model at import time. The service is built
lazily on the first turn that needs it.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.best_effort import best_effort
from core.character_identity import IDENTITY_OWNERS, identity_for
from core.learning_runtime import LearningRuntime, LearningRuntimeError
from core.paths import data_dir
from gui.characters_runtime import (
    MAX_FACT_CHARS,
    CharactersRuntime,
    CharactersRuntimeError,
)

from api.desktop_contract import (
    failure_response,
    success_response,
    validate_operation_request,
)

#: The DA-03 names this surface implements. They are deliberately not added to
#: the read-only bridge contract: they are state-changing and authenticated by a
#: separate session boundary.
CHAT_NEW_SESSION_OPERATION = "chat.new_session"
CHAT_SEND_MESSAGE_OPERATION = "chat.send_message"
CHAT_GET_SESSION_OPERATION = "chat.get_session"
CHAT_LIST_SESSIONS_OPERATION = "chat.list_sessions"
CHARACTERS_LIST_AVAILABLE_OPERATION = "characters.list_available"
CHARACTERS_SELECT_OPERATION = "characters.select"
CHARACTERS_RUNTIME_OPERATION = "characters.runtime"
CHARACTERS_DETAIL_OPERATION = "characters.detail"
CHARACTERS_REMEMBER_OPERATION = "characters.remember"
KNOWLEDGE_ASK_OPERATION = "knowledge.ask"
LEARNING_CATALOG_OPERATION = "learning.catalog"
LEARNING_LESSON_OPERATION = "learning.lesson"
LEARNING_START_OPERATION = "learning.start"
LEARNING_ANSWER_OPERATION = "learning.answer"
LEARNING_PROGRESS_OPERATION = "learning.progress"
LEARNING_RESUME_OPERATION = "learning.resume"

INTERACTIVE_OPERATIONS: tuple[str, ...] = (
    CHAT_NEW_SESSION_OPERATION,
    CHAT_SEND_MESSAGE_OPERATION,
    CHAT_GET_SESSION_OPERATION,
    CHAT_LIST_SESSIONS_OPERATION,
    CHARACTERS_LIST_AVAILABLE_OPERATION,
    CHARACTERS_SELECT_OPERATION,
    CHARACTERS_RUNTIME_OPERATION,
    CHARACTERS_DETAIL_OPERATION,
    CHARACTERS_REMEMBER_OPERATION,
    KNOWLEDGE_ASK_OPERATION,
    LEARNING_CATALOG_OPERATION,
    LEARNING_LESSON_OPERATION,
    LEARNING_START_OPERATION,
    LEARNING_ANSWER_OPERATION,
    LEARNING_PROGRESS_OPERATION,
    LEARNING_RESUME_OPERATION,
)

SESSION_COOKIE = "FAYD_INTERACTIVE_SESSION"
SESSION_TTL_SECONDS = 8 * 60 * 60
MAX_MESSAGE_CHARS = 4_000
MAX_SESSIONS = 32
DEFAULT_TIMEOUT_MS = 60_000

#: The character the workspace opens on. It is the grounded, cited mouth, so a
#: fresh checkout can answer before any model weight is downloaded.
DEFAULT_CHARACTER = "jarvis"


class InteractiveChatError(Exception):
    """One honest, user-facing failure from the interactive conversation."""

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


@dataclass
class _Session:
    token: str
    character: str
    service: Any | None
    created_at: float
    last_seen: float


@dataclass(frozen=True)
class _Character:
    key: str
    name: str
    role: str
    mouth: str
    private: bool
    available: bool
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.name,
            "role": self.role,
            "mouth": self.mouth,
            "private": self.private,
            "available": self.available,
            "reason": self.reason,
        }


def _characters() -> tuple[_Character, ...]:
    rows: list[_Character] = []
    for owner in IDENTITY_OWNERS:
        identity = identity_for(owner)
        private = bool(identity.private)
        rows.append(
            _Character(
                key=identity.owner,
                name=identity.name,
                role=identity.role,
                mouth=identity.mouth,
                private=private,
                available=not private,
                reason=(
                    "Private memory owner: not available in the shared workspace."
                    if private
                    else ""
                ),
            )
        )
    return tuple(rows)


def _character_for(key: str) -> _Character:
    wanted = str(key or "").strip()
    for row in _characters():
        if row.key == wanted or row.mouth == wanted:
            return row
    raise InteractiveChatError(
        "UNKNOWN_CHARACTER",
        f"Unknown character {wanted!r}.",
        status=400,
        next_step="Choose a character from the list the workspace provides.",
    )


def _message_payload(message: Any) -> dict[str, Any]:
    return {
        "id": str(getattr(message, "id", "")),
        "role": str(getattr(getattr(message, "role", ""), "value", getattr(message, "role", ""))),
        "text": str(getattr(message, "text", "")),
        "citations": list(getattr(message, "citations", ()) or ()),
        "created_at": str(getattr(message, "created_at", "")),
    }


def _history(service: Any | None) -> list[dict[str, Any]]:
    if service is None:
        return []
    try:
        messages = service.mode.conversation.messages
    except Exception:
        return []
    return [
        _message_payload(message)
        for message in messages
        if str(getattr(getattr(message, "role", ""), "value", "")) in {"user", "assistant"}
    ]


def _reply_payload(service: Any, reply: Any, character: str) -> dict[str, Any]:
    try:
        conversation_id = str(service.mode.conversation.id)
    except Exception:
        conversation_id = ""
    return {
        "character": character,
        "characters": [row.as_dict() for row in _characters()],
        "conversation_id": conversation_id,
        "history": _history(service),
        "answer_model": str(getattr(reply, "answer_model", "") or ""),
        "provenance": str(getattr(reply, "provenance", "") or ""),
        "citations": list(getattr(reply, "citations", ()) or ()),
        "used_web": bool(getattr(reply, "used_web", False)),
        "learned": bool(getattr(reply, "learned", False)),
        "context_note": str(getattr(reply, "context_note", lambda: "")() or ""),
        "answer_text": str(
            getattr(reply, "answer_text", "") or getattr(reply, "text", "") or ""
        ),
        "relation_facts": list(getattr(reply, "relation_facts", ()) or ()),
        "relation_conflicts": list(getattr(reply, "relation_conflicts", ()) or ()),
        "inferred": list(getattr(reply, "inferred", ()) or ()),
        "connections": list(getattr(reply, "connections", ()) or ()),
        "causal_paths": list(getattr(reply, "causal_paths", ()) or ()),
        "confidence": float(getattr(reply, "confidence", 0.0) or 0.0),
        "confidence_note": str(getattr(reply, "confidence_note", "") or ""),
        "reasoning_trace": str(getattr(reply, "reasoning_trace", "") or ""),
    }


def _session_payload(session: _Session) -> dict[str, Any]:
    return {
        "character": session.character,
        "characters": [row.as_dict() for row in _characters()],
        "history": _history(session.service),
    }


class InteractiveChatRuntime:
    """One process-local set of authenticated, owner-fixed chat sessions."""

    def __init__(
        self,
        *,
        data_root: Path | None = None,
        service_factory: Callable[[], Any] | None = None,
        session_ttl: int = SESSION_TTL_SECONDS,
        max_sessions: int = MAX_SESSIONS,
    ) -> None:
        self._data_root = Path(data_root) if data_root is not None else data_dir()
        self._service_factory = service_factory or self._build_service
        self._session_ttl = max(60, int(session_ttl))
        self._max_sessions = max(1, int(max_sessions))
        self._sessions: dict[str, _Session] = {}
        self._learning: LearningRuntime | None = None
        self._characters: CharactersRuntime | None = None
        self._lock = threading.RLock()

    # -- construction -----------------------------------------------------
    def _build_service(self) -> Any:
        from gui.service import ChatService

        service = ChatService(data_root=self._data_root, no_web=True, start_model=False)
        # The workspace opens on the grounded, cited mouth. A project-model
        # selection loads the checkpoint only when the user asks for it.
        service.use_character(DEFAULT_CHARACTER)
        return service

    def _new_session(self, token: str) -> _Session:
        return _Session(
            token=token,
            character=DEFAULT_CHARACTER,
            service=None,
            created_at=time.time(),
            last_seen=time.time(),
        )

    def _prune(self) -> None:
        now = time.time()
        expired = [
            token
            for token, session in self._sessions.items()
            if now - session.last_seen > self._session_ttl
        ]
        for token in expired:
            self._sessions.pop(token, None)
        if len(self._sessions) <= self._max_sessions:
            return
        oldest = sorted(self._sessions.values(), key=lambda item: item.last_seen)
        for session in oldest[: len(self._sessions) - self._max_sessions]:
            self._sessions.pop(session.token, None)

    def _get(self, token: str) -> _Session:
        session = self._sessions.get(token)
        if session is None:
            raise InteractiveChatError(
                "SESSION_REQUIRED",
                "The interactive session has expired. Reopen the conversation.",
                status=401,
                next_step="Reload the Conversation workspace to start a session.",
            )
        session.last_seen = time.time()
        return session

    def _service(self, session: _Session) -> Any:
        if session.service is None:
            try:
                session.service = self._service_factory()
            except Exception as error:
                raise InteractiveChatError(
                    "CONVERSATION_UNAVAILABLE",
                    f"The conversation engine could not start ({type(error).__name__}).",
                    status=503,
                    next_step="Check the Python installation and the data folder, then retry.",
                    retryable=True,
                ) from error
        return session.service

    # -- operations -------------------------------------------------------
    def open(self, token: str = "") -> tuple[str, dict[str, Any]]:
        with self._lock:
            self._prune()
            if token and token in self._sessions:
                session = self._get(token)
                return token, _session_payload(session)
            new_token = secrets.token_urlsafe(32)
            session = self._new_session(new_token)
            self._sessions[new_token] = session
            return new_token, _session_payload(session)

    def characters(self, token: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            return _session_payload(session)

    def select(self, token: str, character: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            row = _character_for(character)
            if not row.available:
                raise InteractiveChatError(
                    "PRIVATE_CHARACTER",
                    row.reason or "That character is not available in this workspace.",
                    status=403,
                    next_step="Choose a shareable character.",
                )
            service = self._service(session)
            try:
                service.use_character(row.key)
            except Exception as error:
                raise self._unavailable(error, row) from error
            session.character = row.key
            return _session_payload(session)

    def send(self, token: str, message: str, character: str) -> dict[str, Any]:
        text = str(message or "").strip()
        if not text:
            raise InteractiveChatError(
                "EMPTY_MESSAGE",
                "Type a message before sending.",
                status=400,
            )
        if len(text) > MAX_MESSAGE_CHARS:
            raise InteractiveChatError(
                "MESSAGE_TOO_LONG",
                f"A message may be at most {MAX_MESSAGE_CHARS} characters.",
                status=400,
            )
        with self._lock:
            session = self._get(token)
            row = _character_for(character)
            if not row.available:
                raise InteractiveChatError(
                    "PRIVATE_CHARACTER",
                    row.reason or "That character is not available in this workspace.",
                    status=403,
                    next_step="Choose a shareable character.",
                )
            service = self._service(session)
            if row.key != session.character:
                try:
                    service.use_character(row.key)
                except Exception as error:
                    raise self._unavailable(error, row) from error
                session.character = row.key
            try:
                reply = service.ask(text)
            except Exception as error:
                raise InteractiveChatError(
                    "ANSWER_FAILED",
                    f"The conversation engine could not answer ({type(error).__name__}).",
                    status=500,
                    next_step="Retry once; if it still fails, choose another character or restart the workspace.",
                    retryable=True,
                ) from error
            # Persist the turn so the conversation survives a server restart and
            # the same history is readable through chat.list_sessions.
            with best_effort("persist the interactive conversation turn"):
                service.save()
            return _reply_payload(service, reply, session.character)

    def ask_knowledge(self, token: str, question: str) -> dict[str, Any]:
        """Answer one knowledge question from the cited corpus, not the chat."""
        text = str(question or "").strip()
        if not text:
            raise InteractiveChatError(
                "EMPTY_QUESTION",
                "Type a knowledge question before asking.",
                status=400,
            )
        if len(text) > MAX_MESSAGE_CHARS:
            raise InteractiveChatError(
                "QUESTION_TOO_LONG",
                f"A knowledge question may be at most {MAX_MESSAGE_CHARS} characters.",
                status=400,
            )
        with self._lock:
            session = self._get(token)
            service = self._service(session)
            try:
                reply = service.ask_knowledge(text)
            except Exception as error:
                raise InteractiveChatError(
                    "KNOWLEDGE_ANSWER_FAILED",
                    f"The knowledge engine could not answer ({type(error).__name__}).",
                    status=500,
                    next_step=(
                        "Retry once; if it still fails, open the Conversation "
                        "workspace and ask there."
                    ),
                    retryable=True,
                ) from error
            return _reply_payload(service, reply, DEFAULT_CHARACTER)

    # -- characters --------------------------------------------------------
    def _characters_runtime(self) -> CharactersRuntime:
        if self._characters is None:
            self._characters = CharactersRuntime(data_root=self._data_root)
        return self._characters

    @staticmethod
    def _characters_call(action: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        try:
            return action()
        except CharactersRuntimeError as error:
            raise InteractiveChatError(
                error.code,
                error.message,
                status=error.status,
                next_step=error.next_step,
                retryable=error.retryable,
            ) from error

    def characters_runtime(self, token: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            return self._characters_runtime().catalog(
                active=session.character,
                service=session.service,
            ).as_dict()

    def characters_detail(self, token: str, character: str, query: str = "") -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            return self._characters_call(
                lambda: self._characters_runtime().detail(
                    character,
                    active=session.character,
                    service=session.service,
                    query=query,
                )
            )

    def characters_remember(self, token: str, character: str, fact: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            result = self._characters_call(
                lambda: self._characters_runtime().remember(
                    character, fact, active=session.character
                )
            )
            # A remembered fact is the user's own; the session remains on the
            # selected character. The detail is returned with the created flag.
            result["conversation"] = self._characters_runtime().catalog(
                active=session.character, service=session.service
            ).conversation
            return result

    # -- learning ----------------------------------------------------------
    def _learning_runtime(self) -> LearningRuntime:
        if self._learning is None:
            self._learning = LearningRuntime(root=self._data_root)
        return self._learning

    @staticmethod
    def _learning_call(action: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        try:
            return action()
        except LearningRuntimeError as error:
            raise InteractiveChatError(
                error.code,
                error.message,
                status=error.status,
            ) from error

    def learning_catalog(self, token: str) -> dict[str, Any]:
        with self._lock:
            self._get(token)
            return self._learning_call(self._learning_runtime().catalog)

    def learning_lesson(self, token: str, course: str, language: str) -> dict[str, Any]:
        with self._lock:
            self._get(token)
            return self._learning_call(
                lambda: self._learning_runtime().lesson(course, language=language)
            )

    def learning_start(self, token: str, course: str, language: str) -> dict[str, Any]:
        with self._lock:
            self._get(token)
            return self._learning_call(
                lambda: self._learning_runtime().start(course, language=language)
            )

    def learning_answer(
        self,
        token: str,
        session_id: str,
        exercise_id: str,
        option_id: str,
    ) -> dict[str, Any]:
        with self._lock:
            self._get(token)
            return self._learning_call(
                lambda: self._learning_runtime().answer(session_id, exercise_id, option_id)
            )

    def learning_progress(self, token: str) -> dict[str, Any]:
        with self._lock:
            self._get(token)
            return self._learning_call(self._learning_runtime().progress)

    def learning_resume(self, token: str, session_id: str) -> dict[str, Any]:
        with self._lock:
            self._get(token)
            return self._learning_call(
                lambda: self._learning_runtime().resume(session_id)
            )

    def history(self, token: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            return _session_payload(session)

    def new_session(self, token: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            service = self._service(session)
            try:
                service.new_conversation()
            except Exception as error:
                raise InteractiveChatError(
                    "NEW_SESSION_FAILED",
                    f"A new conversation could not be started ({type(error).__name__}).",
                    status=500,
                    retryable=True,
                ) from error
            return _session_payload(session)

    def list_sessions(self, token: str) -> dict[str, Any]:
        with self._lock:
            session = self._get(token)
            service = session.service
            if service is None:
                return {"sessions": []}
            try:
                sessions = list(service.list_sessions())
            except Exception:
                sessions = []
            return {"sessions": sessions}

    @staticmethod
    def _unavailable(error: Exception, row: _Character) -> InteractiveChatError:
        detail = str(error).strip() or type(error).__name__
        return InteractiveChatError(
            "CHARACTER_UNAVAILABLE",
            f"{row.name} cannot answer here: {detail}",
            status=409,
            next_step=(
                "Install or download that character's local model, or choose "
                "Jarvis (internal sources), which needs no model."
            ),
            retryable=False,
        )


# -- HTTP response builders ------------------------------------------------


def _validated(
    request: object,
    *,
    operation: str,
    payload_keys: frozenset[str] | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    return validate_operation_request(
        request,
        operation=operation,
        max_timeout_ms=DEFAULT_TIMEOUT_MS,
        payload_keys=payload_keys,
    )


def _failure(operation: str, request_id: str, error: InteractiveChatError) -> dict[str, Any]:
    category = (
        "unauthorized"
        if error.status in {401, 403}
        else "unavailable"
        if error.status >= 500
        else "invalid"
    )
    return failure_response(
        operation=operation,
        request_id=request_id,
        category=category,
        code=error.code,
        message=error.message if not error.next_step else f"{error.message} {error.next_step}",
        retryable=error.retryable,
    )


def _run(
    request: object,
    *,
    operation: str,
    token: str,
    action: Callable[[str], dict[str, Any]],
    payload_keys: frozenset[str] | None = None,
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(request, operation=operation, payload_keys=payload_keys)
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the interactive conversation contract.",
            status=401 if code == "AUTH_REQUIRED" else 400,
        )
        return error.status, _failure(operation, request_id, error)
    if not token:
        error = InteractiveChatError(
            "SESSION_REQUIRED",
            "The interactive session is missing.",
            status=401,
            next_step="Reload the Conversation workspace to start a session.",
        )
        return 401, _failure(operation, request_id, error)
    try:
        result = action(token)
    except InteractiveChatError as error:
        return error.status, _failure(operation, request_id, error)
    return 200, success_response(operation=operation, request_id=request_id, result=result)


def chat_open_response(
    request: object,
    runtime: InteractiveChatRuntime,
    *,
    token: str = "",
) -> tuple[int, dict[str, Any], str]:
    """Open or reuse the browser's interactive session and mint its cookie."""
    validated, request_id, code = _validated(request, operation=CHAT_NEW_SESSION_OPERATION)
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the interactive conversation contract.",
            status=400,
        )
        return error.status, _failure(CHAT_NEW_SESSION_OPERATION, request_id, error), ""
    new_token, result = runtime.open(token)
    return (
        200,
        success_response(
            operation=CHAT_NEW_SESSION_OPERATION,
            request_id=request_id,
            result=result,
        ),
        new_token,
    )


def chat_send_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=CHAT_SEND_MESSAGE_OPERATION,
        payload_keys=frozenset({"message", "character"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the interactive conversation contract.",
            status=400,
        )
        return error.status, _failure(CHAT_SEND_MESSAGE_OPERATION, request_id, error)
    if not token:
        error = InteractiveChatError(
            "SESSION_REQUIRED",
            "The interactive session is missing.",
            status=401,
            next_step="Reload the Conversation workspace to start a session.",
        )
        return 401, _failure(CHAT_SEND_MESSAGE_OPERATION, request_id, error)
    payload = validated["payload"]
    message = payload.get("message")
    character = payload.get("character")
    if not isinstance(message, str) or not isinstance(character, str):
        error = InteractiveChatError("INVALID_REQUEST", "The message and character must be text.", status=400)
        return 400, _failure(CHAT_SEND_MESSAGE_OPERATION, request_id, error)
    try:
        result = runtime.send(token, message, character)
    except InteractiveChatError as error:
        return error.status, _failure(CHAT_SEND_MESSAGE_OPERATION, request_id, error)
    return 200, success_response(
        operation=CHAT_SEND_MESSAGE_OPERATION,
        request_id=request_id,
        result=result,
    )


def chat_get_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=CHAT_GET_SESSION_OPERATION,
        token=token,
        action=runtime.history,
    )


def chat_list_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=CHAT_LIST_SESSIONS_OPERATION,
        token=token,
        action=runtime.list_sessions,
    )


def chat_new_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=CHAT_NEW_SESSION_OPERATION,
        token=token,
        action=runtime.new_session,
    )


def knowledge_ask_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=KNOWLEDGE_ASK_OPERATION,
        payload_keys=frozenset({"question"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the knowledge answer contract.",
            status=400,
        )
        return error.status, _failure(KNOWLEDGE_ASK_OPERATION, request_id, error)
    if not token:
        error = InteractiveChatError(
            "SESSION_REQUIRED",
            "The interactive session is missing.",
            status=401,
            next_step="Reload the Memory workspace to start a session.",
        )
        return 401, _failure(KNOWLEDGE_ASK_OPERATION, request_id, error)
    question = validated["payload"].get("question")
    if not isinstance(question, str):
        error = InteractiveChatError(
            "INVALID_REQUEST", "The question must be text.", status=400
        )
        return 400, _failure(KNOWLEDGE_ASK_OPERATION, request_id, error)
    try:
        result = runtime.ask_knowledge(token, question)
    except InteractiveChatError as error:
        return error.status, _failure(KNOWLEDGE_ASK_OPERATION, request_id, error)
    return 200, success_response(
        operation=KNOWLEDGE_ASK_OPERATION,
        request_id=request_id,
        result=result,
    )


def _learning_language(value: object) -> str | None:
    language = str(value or "").strip().lower()
    return language if language in {"en", "ar"} else None


def learning_catalog_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=LEARNING_CATALOG_OPERATION,
        token=token,
        action=runtime.learning_catalog,
    )


def learning_progress_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=LEARNING_PROGRESS_OPERATION,
        token=token,
        action=runtime.learning_progress,
    )


def learning_lesson_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _learning_course_response(
        request,
        runtime,
        token=token,
        operation=LEARNING_LESSON_OPERATION,
        action=runtime.learning_lesson,
    )


def learning_start_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _learning_course_response(
        request,
        runtime,
        token=token,
        operation=LEARNING_START_OPERATION,
        action=runtime.learning_start,
    )


def _learning_course_response(
    request: object,
    runtime: InteractiveChatRuntime,
    *,
    token: str,
    operation: str,
    action: Callable[[str, str, str], dict[str, Any]],
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=operation,
        payload_keys=frozenset({"course", "language"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the learning contract.",
            status=401 if code == "AUTH_REQUIRED" else 400,
        )
        return error.status, _failure(operation, request_id, error)
    if not token:
        return 401, _failure(
            operation,
            request_id,
            InteractiveChatError(
                "SESSION_REQUIRED",
                "The interactive session is missing.",
                status=401,
                next_step="Reload the Learning workspace to start a session.",
            ),
        )
    course = validated["payload"].get("course")
    language = _learning_language(validated["payload"].get("language"))
    if not isinstance(course, str) or not course.strip() or language is None:
        error = InteractiveChatError(
            "INVALID_REQUEST",
            "The course must be text and the language must be en or ar.",
            status=400,
        )
        return 400, _failure(operation, request_id, error)
    try:
        result = action(token, course, language)
    except InteractiveChatError as error:
        return error.status, _failure(operation, request_id, error)
    return 200, success_response(operation=operation, request_id=request_id, result=result)


def learning_answer_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=LEARNING_ANSWER_OPERATION,
        payload_keys=frozenset({"session_id", "exercise_id", "option_id"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the learning answer contract.",
            status=401 if code == "AUTH_REQUIRED" else 400,
        )
        return error.status, _failure(LEARNING_ANSWER_OPERATION, request_id, error)
    if not token:
        return 401, _failure(
            LEARNING_ANSWER_OPERATION,
            request_id,
            InteractiveChatError(
                "SESSION_REQUIRED",
                "The interactive session is missing.",
                status=401,
                next_step="Reload the Learning workspace to start a session.",
            ),
        )
    payload = validated["payload"]
    session_id = payload.get("session_id")
    exercise_id = payload.get("exercise_id")
    option_id = payload.get("option_id")
    if not all(isinstance(value, str) and value.strip() for value in (session_id, exercise_id, option_id)):
        error = InteractiveChatError(
            "INVALID_REQUEST",
            "The session, exercise, and option must be text.",
            status=400,
        )
        return 400, _failure(LEARNING_ANSWER_OPERATION, request_id, error)
    try:
        result = runtime.learning_answer(token, session_id, exercise_id, option_id)
    except InteractiveChatError as error:
        return error.status, _failure(LEARNING_ANSWER_OPERATION, request_id, error)
    return 200, success_response(
        operation=LEARNING_ANSWER_OPERATION,
        request_id=request_id,
        result=result,
    )


def learning_resume_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=LEARNING_RESUME_OPERATION,
        payload_keys=frozenset({"session_id"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the learning resume contract.",
            status=401 if code == "AUTH_REQUIRED" else 400,
        )
        return error.status, _failure(LEARNING_RESUME_OPERATION, request_id, error)
    if not token:
        return 401, _failure(
            LEARNING_RESUME_OPERATION,
            request_id,
            InteractiveChatError(
                "SESSION_REQUIRED",
                "The interactive session is missing.",
                status=401,
                next_step="Reload the Learning workspace to start a session.",
            ),
        )
    session_id = validated["payload"].get("session_id")
    if not isinstance(session_id, str) or not session_id.strip():
        error = InteractiveChatError("INVALID_REQUEST", "The session id must be text.", status=400)
        return 400, _failure(LEARNING_RESUME_OPERATION, request_id, error)
    try:
        result = runtime.learning_resume(token, session_id)
    except InteractiveChatError as error:
        return error.status, _failure(LEARNING_RESUME_OPERATION, request_id, error)
    return 200, success_response(
        operation=LEARNING_RESUME_OPERATION,
        request_id=request_id,
        result=result,
    )


def characters_list_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=CHARACTERS_LIST_AVAILABLE_OPERATION,
        token=token,
        action=runtime.characters,
    )


def characters_select_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=CHARACTERS_SELECT_OPERATION,
        payload_keys=frozenset({"character"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the character selection contract.",
            status=400,
        )
        return error.status, _failure(CHARACTERS_SELECT_OPERATION, request_id, error)
    if not token:
        error = InteractiveChatError(
            "SESSION_REQUIRED",
            "The interactive session is missing.",
            status=401,
            next_step="Reload the Conversation workspace to start a session.",
        )
        return 401, _failure(CHARACTERS_SELECT_OPERATION, request_id, error)
    character = validated["payload"].get("character")
    if not isinstance(character, str):
        error = InteractiveChatError("INVALID_REQUEST", "The character must be text.", status=400)
        return 400, _failure(CHARACTERS_SELECT_OPERATION, request_id, error)
    try:
        result = runtime.select(token, character)
    except InteractiveChatError as error:
        return error.status, _failure(CHARACTERS_SELECT_OPERATION, request_id, error)
    return 200, success_response(
        operation=CHARACTERS_SELECT_OPERATION,
        request_id=request_id,
        result=result,
    )



def characters_runtime_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    return _run(
        request,
        operation=CHARACTERS_RUNTIME_OPERATION,
        token=token,
        action=runtime.characters_runtime,
    )


def characters_detail_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=CHARACTERS_DETAIL_OPERATION,
        payload_keys=frozenset({"character", "query"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the character detail contract.",
            status=401 if code == "AUTH_REQUIRED" else 400,
        )
        return error.status, _failure(CHARACTERS_DETAIL_OPERATION, request_id, error)
    if not token:
        return 401, _failure(
            CHARACTERS_DETAIL_OPERATION,
            request_id,
            InteractiveChatError(
                "SESSION_REQUIRED",
                "The interactive session is missing.",
                status=401,
                next_step="Reload the Characters workspace to start a session.",
            ),
        )
    character = validated["payload"].get("character")
    query = validated["payload"].get("query", "")
    if not isinstance(character, str) or not character.strip():
        error = InteractiveChatError("INVALID_REQUEST", "The character must be text.", status=400)
        return 400, _failure(CHARACTERS_DETAIL_OPERATION, request_id, error)
    if not isinstance(query, str):
        error = InteractiveChatError("INVALID_REQUEST", "The query must be text.", status=400)
        return 400, _failure(CHARACTERS_DETAIL_OPERATION, request_id, error)
    try:
        result = runtime.characters_detail(token, character, query)
    except InteractiveChatError as error:
        return error.status, _failure(CHARACTERS_DETAIL_OPERATION, request_id, error)
    return 200, success_response(
        operation=CHARACTERS_DETAIL_OPERATION,
        request_id=request_id,
        result=result,
    )


def characters_remember_response(
    request: object, runtime: InteractiveChatRuntime, *, token: str
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = _validated(
        request,
        operation=CHARACTERS_REMEMBER_OPERATION,
        payload_keys=frozenset({"character", "fact"}),
    )
    if validated is None:
        error = InteractiveChatError(
            code or "INVALID_REQUEST",
            "The request did not match the character memory contract.",
            status=401 if code == "AUTH_REQUIRED" else 400,
        )
        return error.status, _failure(CHARACTERS_REMEMBER_OPERATION, request_id, error)
    if not token:
        return 401, _failure(
            CHARACTERS_REMEMBER_OPERATION,
            request_id,
            InteractiveChatError(
                "SESSION_REQUIRED",
                "The interactive session is missing.",
                status=401,
                next_step="Reload the Characters workspace to start a session.",
            ),
        )
    character = validated["payload"].get("character")
    fact = validated["payload"].get("fact")
    if not isinstance(character, str) or not isinstance(fact, str):
        error = InteractiveChatError("INVALID_REQUEST", "The character and fact must be text.", status=400)
        return 400, _failure(CHARACTERS_REMEMBER_OPERATION, request_id, error)
    if len(fact) > MAX_FACT_CHARS:
        error = InteractiveChatError(
            "FACT_TOO_LONG", f"A fact may be at most {MAX_FACT_CHARS} characters.", status=400
        )
        return 400, _failure(CHARACTERS_REMEMBER_OPERATION, request_id, error)
    try:
        result = runtime.characters_remember(token, character, fact)
    except InteractiveChatError as error:
        return error.status, _failure(CHARACTERS_REMEMBER_OPERATION, request_id, error)
    return 200, success_response(
        operation=CHARACTERS_REMEMBER_OPERATION,
        request_id=request_id,
        result=result,
    )


def cookie_header(token: str, *, max_age: int = SESSION_TTL_SECONDS) -> str:
    """The one HttpOnly cookie the browser sends; React never reads it."""
    return (
        f"{SESSION_COOKIE}={token}; Path=/api/; HttpOnly; SameSite=Strict; "
        f"Max-Age={max(60, int(max_age))}"
    )


__all__ = [
    "CHARACTERS_DETAIL_OPERATION",
    "CHARACTERS_LIST_AVAILABLE_OPERATION",
    "CHARACTERS_REMEMBER_OPERATION",
    "CHARACTERS_RUNTIME_OPERATION",
    "CHARACTERS_SELECT_OPERATION",
    "CHAT_GET_SESSION_OPERATION",
    "CHAT_LIST_SESSIONS_OPERATION",
    "CHAT_NEW_SESSION_OPERATION",
    "CHAT_SEND_MESSAGE_OPERATION",
    "DEFAULT_CHARACTER",
    "INTERACTIVE_OPERATIONS",
    "KNOWLEDGE_ASK_OPERATION",
    "LEARNING_ANSWER_OPERATION",
    "LEARNING_CATALOG_OPERATION",
    "LEARNING_LESSON_OPERATION",
    "LEARNING_PROGRESS_OPERATION",
    "LEARNING_RESUME_OPERATION",
    "LEARNING_START_OPERATION",
    "SESSION_COOKIE",
    "InteractiveChatError",
    "InteractiveChatRuntime",
    "characters_detail_response",
    "characters_list_response",
    "characters_remember_response",
    "characters_runtime_response",
    "characters_select_response",
    "chat_get_response",
    "chat_list_response",
    "chat_new_response",
    "chat_open_response",
    "chat_send_response",
    "cookie_header",
    "knowledge_ask_response",
    "learning_answer_response",
    "learning_catalog_response",
    "learning_lesson_response",
    "learning_progress_response",
    "learning_resume_response",
    "learning_start_response",
]
