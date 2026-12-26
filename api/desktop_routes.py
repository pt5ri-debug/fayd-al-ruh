"""The closed set of same-origin desktop operation routes."""

from __future__ import annotations

HEALTH_ROUTE = "/api/health"
READY_ROUTE = "/api/health/ready"
APP_INFO_ROUTE = "/api/app/info"
APP_FEATURES_ROUTE = "/api/app/features"

BRIDGE_ROUTES: tuple[str, ...] = (
    HEALTH_ROUTE,
    READY_ROUTE,
    APP_INFO_ROUTE,
    APP_FEATURES_ROUTE,
)

__all__ = [
    "APP_FEATURES_ROUTE",
    "APP_INFO_ROUTE",
    "BRIDGE_ROUTES",
    "HEALTH_ROUTE",
    "READY_ROUTE",
]
