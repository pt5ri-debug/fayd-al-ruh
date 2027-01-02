"""The closed set of same-origin desktop operation routes."""

from __future__ import annotations

HEALTH_ROUTE = "/api/health"
READY_ROUTE = "/api/health/ready"
APP_INFO_ROUTE = "/api/app/info"
APP_FEATURES_ROUTE = "/api/app/features"
HOME_STATUS_ROUTE = "/api/home/status"
CONVERSATION_STATUS_ROUTE = "/api/conversation/status"
MEMORY_STATUS_ROUTE = "/api/memory/status"
LEARNING_STATUS_ROUTE = "/api/learning/status"
CHARACTERS_CATALOG_ROUTE = "/api/characters/catalog"
STUDIOS_STATUS_ROUTE = "/api/studios/status"
SETTINGS_STATUS_ROUTE = "/api/settings/status"
LEARNING_CURRICULUM_ROUTE = "/api/learning/curriculum"

#: The interactive conversation surface (R8-A0.10.01). These routes are
#: state-changing and are authenticated by an HttpOnly session cookie, so they
#: are deliberately separate from ``BRIDGE_ROUTES`` (the read-only, owner-free
#: contract). The operation names are the DA-03 chat/character names.
CHAT_NEW_SESSION_ROUTE = "/api/chat/new_session"
CHAT_SEND_MESSAGE_ROUTE = "/api/chat/send_message"
CHAT_GET_SESSION_ROUTE = "/api/chat/get_session"
CHAT_LIST_SESSIONS_ROUTE = "/api/chat/list_sessions"
CHARACTERS_LIST_AVAILABLE_ROUTE = "/api/characters/list_available"
CHARACTERS_SELECT_ROUTE = "/api/characters/select"
CHARACTERS_RUNTIME_ROUTE = "/api/characters/runtime"
CHARACTERS_DETAIL_ROUTE = "/api/characters/detail"
CHARACTERS_REMEMBER_ROUTE = "/api/characters/remember"
KNOWLEDGE_ASK_ROUTE = "/api/knowledge/ask"

#: R8-A0.10.03: the learning activity runtime. It is a separate authenticated
#: interactive surface, not part of the read-only Browser Bridge contract, and
#: it never exposes raw corpus search (D-C remains in force).
LEARNING_CATALOG_ROUTE = "/api/learning/catalog"
LEARNING_LESSON_ROUTE = "/api/learning/lesson"
LEARNING_START_ROUTE = "/api/learning/start"
LEARNING_ANSWER_ROUTE = "/api/learning/answer"
LEARNING_PROGRESS_ROUTE = "/api/learning/progress"
LEARNING_RESUME_ROUTE = "/api/learning/resume"

INTERACTIVE_ROUTES: tuple[str, ...] = (
    CHAT_NEW_SESSION_ROUTE,
    CHAT_SEND_MESSAGE_ROUTE,
    CHAT_GET_SESSION_ROUTE,
    CHAT_LIST_SESSIONS_ROUTE,
    CHARACTERS_LIST_AVAILABLE_ROUTE,
    CHARACTERS_SELECT_ROUTE,
    CHARACTERS_RUNTIME_ROUTE,
    CHARACTERS_DETAIL_ROUTE,
    CHARACTERS_REMEMBER_ROUTE,
    KNOWLEDGE_ASK_ROUTE,
    LEARNING_CATALOG_ROUTE,
    LEARNING_LESSON_ROUTE,
    LEARNING_START_ROUTE,
    LEARNING_ANSWER_ROUTE,
    LEARNING_PROGRESS_ROUTE,
    LEARNING_RESUME_ROUTE,
)

#: Excluded by the owner's D-C decision (recorded in R7-A0.09): ``knowledge.search``
#: is not authorized through the Browser Bridge. The path is named here so the
#: exclusion stays traceable, and it is deliberately absent from ``BRIDGE_ROUTES``,
#: so the bridge's closed table answers 404 for it.
KNOWLEDGE_SEARCH_ROUTE = "/api/knowledge/search"
EXCLUDED_ROUTES: tuple[str, ...] = (KNOWLEDGE_SEARCH_ROUTE,)

BRIDGE_ROUTES: tuple[str, ...] = (
    HEALTH_ROUTE,
    READY_ROUTE,
    APP_INFO_ROUTE,
    APP_FEATURES_ROUTE,
    HOME_STATUS_ROUTE,
    CONVERSATION_STATUS_ROUTE,
    MEMORY_STATUS_ROUTE,
    LEARNING_STATUS_ROUTE,
    CHARACTERS_CATALOG_ROUTE,
    STUDIOS_STATUS_ROUTE,
    SETTINGS_STATUS_ROUTE,
    LEARNING_CURRICULUM_ROUTE,
)

__all__ = [
    "APP_FEATURES_ROUTE",
    "APP_INFO_ROUTE",
    "BRIDGE_ROUTES",
    "CHARACTERS_CATALOG_ROUTE",
    "CHARACTERS_DETAIL_ROUTE",
    "CHARACTERS_LIST_AVAILABLE_ROUTE",
    "CHARACTERS_REMEMBER_ROUTE",
    "CHARACTERS_RUNTIME_ROUTE",
    "CHARACTERS_SELECT_ROUTE",
    "CHAT_GET_SESSION_ROUTE",
    "CHAT_LIST_SESSIONS_ROUTE",
    "CHAT_NEW_SESSION_ROUTE",
    "CHAT_SEND_MESSAGE_ROUTE",
    "CONVERSATION_STATUS_ROUTE",
    "EXCLUDED_ROUTES",
    "HEALTH_ROUTE",
    "HOME_STATUS_ROUTE",
    "INTERACTIVE_ROUTES",
    "KNOWLEDGE_ASK_ROUTE",
    "KNOWLEDGE_SEARCH_ROUTE",
    "LEARNING_ANSWER_ROUTE",
    "LEARNING_CATALOG_ROUTE",
    "LEARNING_CURRICULUM_ROUTE",
    "LEARNING_LESSON_ROUTE",
    "LEARNING_PROGRESS_ROUTE",
    "LEARNING_RESUME_ROUTE",
    "LEARNING_START_ROUTE",
    "LEARNING_STATUS_ROUTE",
    "MEMORY_STATUS_ROUTE",
    "READY_ROUTE",
    "SETTINGS_STATUS_ROUTE",
    "STUDIOS_STATUS_ROUTE",
]
