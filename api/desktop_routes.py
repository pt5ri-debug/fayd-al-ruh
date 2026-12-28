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
KNOWLEDGE_SEARCH_ROUTE = "/api/knowledge/search"
LEARNING_CURRICULUM_ROUTE = "/api/learning/curriculum"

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
    KNOWLEDGE_SEARCH_ROUTE,
    LEARNING_CURRICULUM_ROUTE,
)

__all__ = [
    "APP_FEATURES_ROUTE",
    "APP_INFO_ROUTE",
    "BRIDGE_ROUTES",
    "CHARACTERS_CATALOG_ROUTE",
    "CONVERSATION_STATUS_ROUTE",
    "HEALTH_ROUTE",
    "HOME_STATUS_ROUTE",
    "KNOWLEDGE_SEARCH_ROUTE",
    "LEARNING_CURRICULUM_ROUTE",
    "LEARNING_STATUS_ROUTE",
    "MEMORY_STATUS_ROUTE",
    "READY_ROUTE",
    "SETTINGS_STATUS_ROUTE",
    "STUDIOS_STATUS_ROUTE",
]
