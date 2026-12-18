"""A small, explicit route table for the local API."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    """One method/path pattern and the handler that serves it."""

    method: str
    pattern: re.Pattern[str]
    handler: str
    auth_required: bool = True


@dataclass(frozen=True)
class RouteMatch:
    route: Route
    params: dict[str, str]


def _route(method: str, pattern: str, handler: str, *, auth: bool = True) -> Route:
    return Route(method=method, pattern=re.compile(pattern), handler=handler, auth_required=auth)


ROUTES: tuple[Route, ...] = (
    _route("GET", r"^/health$", "health", auth=False),
    _route("GET", r"^/ready$", "ready", auth=False),
    _route("GET", r"^/v1/characters$", "characters"),
    _route("GET", r"^/v1/audit$", "audit"),
    _route("POST", r"^/v1/memory/recall$", "recall"),
    _route("POST", r"^/v1/memory/search$", "recall"),
    _route("POST", r"^/v1/memory/remember$", "remember"),
    _route("POST", r"^/v1/memory/promote$", "promote"),
    _route("GET", r"^/v1/memory/(?P<record_id>[^/]+)$", "get_record"),
    _route("PATCH", r"^/v1/memory/(?P<record_id>[^/]+)$", "update_record"),
    _route("DELETE", r"^/v1/memory/(?P<record_id>[^/]+)$", "archive_record"),
)


class Router:
    """Match a method and path against the fixed route table."""

    def __init__(self, routes: tuple[Route, ...] = ROUTES) -> None:
        self.routes = routes

    def match(self, method: str, path: str) -> RouteMatch | None:
        normalized = path.rstrip("/") or "/"
        for route in self.routes:
            if route.method != method:
                continue
            found = route.pattern.fullmatch(normalized)
            if found is not None:
                return RouteMatch(route=route, params=found.groupdict())
        return None

    def allowed_methods(self, path: str) -> tuple[str, ...]:
        normalized = path.rstrip("/") or "/"
        return tuple(
            route.method for route in self.routes if route.pattern.fullmatch(normalized) is not None
        )


__all__ = ["ROUTES", "Route", "RouteMatch", "Router"]
