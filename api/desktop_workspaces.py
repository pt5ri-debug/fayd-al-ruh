"""Safe, backend-backed read models for the seven React workspaces.

These operations report **application and architecture state only**. They never
select an owner, read a memory record, open a character's learning store, return
a path, or expose a bearer token. Each operation is a fixed same-origin route
with one exact request envelope and one exact result shape.

The read models are deliberately composed from the project's existing services:

* :mod:`api.desktop_app` supplies the public build metadata and the fixed
  optional-runtime feature list;
* :mod:`api.lifecycle` supplies the Local API's *configuration* state and token
  presence (never the token, its path, or its contents);
* :mod:`core.character_learning` and :mod:`core.learning_isolation` supply the
  public character catalog and the privacy scope already enforced in Python;
* :mod:`core.memory_db`, :mod:`core.learning_events`, and the project path
  helpers supply architecture metadata and boolean storage availability;
* :mod:`core.optional_deps` supplies the real optional-runtime state used by the
  Studios read model.

No operation here is owner-scoped. D-07 remains design-proposed, so message
submission, conversation history, memory records, character configuration, and
Romance/knowledge-base studio operations stay blocked and are reported as such.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable, Mapping
from typing import Any

from api.desktop_app import PUBLIC_FEATURE_KEYS, app_features, app_info
from api.desktop_contract import (
    failure_response,
    success_response,
    validate_operation_request,
)
from api.desktop_routes import (
    CHARACTERS_CATALOG_ROUTE,
    CONVERSATION_STATUS_ROUTE,
    HOME_STATUS_ROUTE,
    KNOWLEDGE_SEARCH_ROUTE,
    LEARNING_CURRICULUM_ROUTE,
    LEARNING_STATUS_ROUTE,
    MEMORY_STATUS_ROUTE,
    SETTINGS_STATUS_ROUTE,
    STUDIOS_STATUS_ROUTE,
)

HOME_STATUS_OPERATION = "home.status"
CONVERSATION_STATUS_OPERATION = "conversation.status"
MEMORY_STATUS_OPERATION = "memory.status"
LEARNING_STATUS_OPERATION = "learning.status"
CHARACTERS_CATALOG_OPERATION = "characters.catalog"
STUDIOS_STATUS_OPERATION = "studios.status"
SETTINGS_STATUS_OPERATION = "settings.status"
KNOWLEDGE_SEARCH_OPERATION = "knowledge.search"
LEARNING_CURRICULUM_OPERATION = "learning.curriculum"

#: Public memory schema version for the read model. Kept in step with
#: ``core.memory_db.SCHEMA_VERSION`` by a focused test so the HTTP layer never
#: imports a storage module.
MEMORY_SCHEMA_VERSION = 1

HOME_STATUS_MAX_TIMEOUT_MS = 5_000
CONVERSATION_STATUS_MAX_TIMEOUT_MS = 5_000
MEMORY_STATUS_MAX_TIMEOUT_MS = 3_000
LEARNING_STATUS_MAX_TIMEOUT_MS = 3_000
CHARACTERS_CATALOG_MAX_TIMEOUT_MS = 3_000
STUDIOS_STATUS_MAX_TIMEOUT_MS = 5_000
SETTINGS_STATUS_MAX_TIMEOUT_MS = 5_000
KNOWLEDGE_SEARCH_MAX_TIMEOUT_MS = 5_000
LEARNING_CURRICULUM_MAX_TIMEOUT_MS = 5_000

LOCAL_API_STATES = frozenset(
    {
        "disabled",
        "stopped",
        "running",
        "starting",
        "stopping",
        "unavailable",
        "failed",
    }
)
FEATURE_STATES = frozenset({"available", "missing_packages", "needs_system", "unavailable"})
CHARACTER_SCOPES = frozenset({"shareable", "private", "project"})
STUDIO_STATES = frozenset(
    {"available", "missing_packages", "needs_system", "unavailable", "gated", "empty"}
)
CONVERSATION_STATES = frozenset(
    {"available", "runtime_missing", "no_model", "unavailable", "approval_required", "blocked"}
)
SERVICE_STATES = frozenset({"connected", "unavailable"})
BLOCKED_BY_D07 = "D-07"

_APP_INFO_KEYS = frozenset(
    {"name", "version", "packaging", "python_version", "default_interface", "offline"}
)
_LOCAL_API_KEYS = frozenset(
    {
        "enabled",
        "config_valid",
        "state",
        "running",
        "ready",
        "managed",
        "host",
        "port",
        "token_provisioned",
        "token_valid",
    }
)
_CHARACTER_KEYS = frozenset({"key", "name", "role", "scope"})
_MEMORY_KEYS = frozenset({"storage", "categories", "knowledge", "access"})
_MEMORY_STORAGE_KEYS = frozenset({"present", "schema_version"})
_MEMORY_CATEGORY_KEYS = frozenset({"key", "durable"})
_MEMORY_KNOWLEDGE_KEYS = frozenset({"base_present", "index_present"})
_MEMORY_ACCESS_KEYS = frozenset({"owner_scoped_reads", "private_owner_excluded"})
_LEARNING_KEYS = frozenset({"storage", "kinds", "training", "privacy", "aggregate"})
_LEARNING_STORAGE_KEYS = frozenset({"present", "schema_version"})
_LEARNING_KIND_KEYS = frozenset({"key"})
_LEARNING_TRAINING_KEYS = frozenset({"state"})
_LEARNING_PRIVACY_KEYS = frozenset(
    {"shareable_owners", "private_owners", "private_owner_excluded"}
)
_LEARNING_AGGREGATE_KEYS = frozenset({"available", "owner_scoped_reads"})
_STUDIOS_KEYS = frozenset({"studios"})
_STUDIO_KEYS = frozenset({"key", "state", "feature"})
_CONVERSATION_KEYS = frozenset({"services", "boundaries"})
_CONVERSATION_SERVICE_ROW_KEYS = frozenset({"key", "state", "owner_scoped", "blocked_by"})
_CONVERSATION_BOUNDARY_KEYS = frozenset(
    {"token_in_react", "history_exposed", "owner_selected"}
)
_HOME_KEYS = frozenset({"app", "local_api", "summaries", "services"})
_HOME_SUMMARY_KEYS = frozenset(
    {"characters", "memory_categories", "learning_kinds", "studios", "features"}
)
_HOME_CHARACTER_SUMMARY_KEYS = frozenset({"total", "shareable", "private", "project"})
_HOME_STUDIO_SUMMARY_KEYS = frozenset({"total", "available", "gated"})
_HOME_FEATURE_SUMMARY_KEYS = frozenset({"available", "total"})
_SETTINGS_KEYS = frozenset({"app", "local_api", "features", "data"})
_SETTINGS_FEATURE_KEYS = frozenset({"available", "total"})
_SETTINGS_DATA_KEYS = frozenset(
    {
        "data_root_present",
        "memory_store_present",
        "learning_store_present",
        "knowledge_base_present",
    }
)
_KNOWLEDGE_SEARCH_PAYLOAD_KEYS = frozenset({"query", "limit"})
_KNOWLEDGE_SEARCH_KEYS = frozenset({"query", "available", "results"})
_KNOWLEDGE_HIT_KEYS = frozenset({"title", "snippet", "source", "category", "score"})
_CURRICULUM_KEYS = frozenset({"courses", "categories", "summary"})
_CURRICULUM_COURSE_KEYS = frozenset({"key", "label", "category", "concepts", "relations"})
_CURRICULUM_CATEGORY_KEYS = frozenset({"label", "courses"})
_CURRICULUM_SUMMARY_KEYS = frozenset({"courses", "concepts", "relations"})

#: The public catalog order: the seven characters, then the project model.
_CATALOG_KEYS: tuple[str, ...] = (
    "sources",
    "ultron",
    "vision",
    "banner",
    "natasha",
    "hakeem",
    "cloud",
    "model",
)
_MEMORY_CATEGORIES: tuple[tuple[str, bool], ...] = (
    ("working", False),
    ("episodic", True),
    ("semantic", True),
    ("procedural", True),
)
_STUDIO_SPECS: tuple[tuple[str, str], ...] = (
    ("code", "coder"),
    ("presentation", "pptx"),
    ("docs", "docs"),
    ("knowledge", ""),
    ("training", "training"),
    ("scene", ""),
    ("romance", ""),
    ("workplace", ""),
)
_CONVERSATION_SERVICE_KEYS: tuple[str, ...] = (
    "grounded_answers",
    "local_model_answers",
    "cloud_answers",
    "message_submission",
    "conversation_history",
)
_FEATURE_KEYS = frozenset(PUBLIC_FEATURE_KEYS)
_STUDIO_FEATURE_KEYS = frozenset({"", "coder", "pptx", "docs", "training"})


# ---------------------------------------------------------------- primitives


def _is_text(value: object, *, maximum: int = 200) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= maximum


def _is_optional_text(value: object, *, maximum: int = 200) -> bool:
    return isinstance(value, str) and len(value) <= maximum


def _is_bool(value: object) -> bool:
    return isinstance(value, bool)


def _is_int(value: object, *, minimum: int = 0, maximum: int = 100) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and minimum <= value <= maximum


def _is_exact(value: object, keys: frozenset[str]) -> bool:
    return isinstance(value, Mapping) and set(value) == keys


def _valid_app_info(value: object) -> bool:
    if not _is_exact(value, _APP_INFO_KEYS):
        return False
    assert isinstance(value, Mapping)
    return (
        _is_text(value.get("name"), maximum=64)
        and _is_text(value.get("version"), maximum=64)
        and value.get("packaging") in {"source", "frozen"}
        and _is_text(value.get("python_version"), maximum=8)
        and value.get("default_interface") == "tkinter"
        and value.get("offline") in {"enforced", "requested", "not_enforced"}
    )


def _valid_local_api(value: object) -> bool:
    if not _is_exact(value, _LOCAL_API_KEYS):
        return False
    assert isinstance(value, Mapping)
    return (
        _is_bool(value.get("enabled"))
        and _is_bool(value.get("config_valid"))
        and value.get("state") in LOCAL_API_STATES
        and _is_bool(value.get("running"))
        and _is_bool(value.get("ready"))
        and _is_bool(value.get("managed"))
        and value.get("host") in {"", "127.0.0.1", "::1"}
        and _is_int(value.get("port"), maximum=65_535)
        and _is_bool(value.get("token_provisioned"))
        and _is_bool(value.get("token_valid"))
    )


# ------------------------------------------------------------------- readers


def _feature_states() -> dict[str, str]:
    try:
        rows = app_features()
    except Exception:
        return {}
    return {str(row.get("key")): str(row.get("state")) for row in rows if isinstance(row, Mapping)}


def _feature_state(key: str, states: Mapping[str, str] | None = None) -> str:
    value = (states or _feature_states()).get(key, "unavailable")
    return value if value in FEATURE_STATES else "unavailable"


def _optional_feature_state(key: str) -> str:
    try:
        from core.optional_deps import status

        detail = status(key)
    except Exception:
        return "unavailable"
    if not detail.python_ok:
        return "missing_packages"
    if not detail.system_ok:
        return "needs_system"
    return "available"


def _local_api_status(snapshot: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Read the Local API's configuration state and token *presence* only."""
    try:
        from api.lifecycle import ApiLifecycleManager

        status = ApiLifecycleManager().status()
        enabled = bool(status.enabled)
        config_valid = bool(status.config_valid)
        state = str(status.state)
        running = bool(status.running)
        ready = bool(status.ready)
        host = status.host if status.host in {"127.0.0.1", "::1"} else ""
        port = int(status.port) if 0 < int(status.port) <= 65_535 else 0
        token_provisioned = bool(status.token.present)
        token_valid = bool(status.token.valid)
    except Exception:
        enabled = False
        config_valid = False
        state = "unavailable"
        running = False
        ready = False
        host = ""
        port = 0
        token_provisioned = False
        token_valid = False

    managed = snapshot is not None
    if isinstance(snapshot, Mapping):
        state = str(snapshot.get("state") or state)
        if state == "ready":
            state = "running"
        running = bool(snapshot.get("running", running))
        ready = bool(snapshot.get("ready", ready))
        host = str(snapshot.get("host") or host)
        try:
            port = int(snapshot.get("port") or port)
        except (TypeError, ValueError):
            port = 0
    if state not in LOCAL_API_STATES:
        state = "unavailable"
    if host not in {"", "127.0.0.1", "::1"}:
        host = ""
    if not 0 < port <= 65_535:
        port = 0
    return {
        "enabled": enabled,
        "config_valid": config_valid,
        "state": state,
        "running": running,
        "ready": ready,
        "managed": managed,
        "host": host,
        "port": port,
        "token_provisioned": token_provisioned,
        "token_valid": token_valid,
    }


def _public_characters() -> list[dict[str, str]]:
    from core.character_learning import CHARACTER_KEYS, PERSONAS, PROJECT_MODEL_KEY
    from core.learning_isolation import is_main_model, is_private

    keys = (*CHARACTER_KEYS, PROJECT_MODEL_KEY)
    rows: list[dict[str, str]] = []
    for key in keys:
        persona = PERSONAS.get(key)
        if persona is None:
            continue
        if is_main_model(key):
            scope = "project"
        elif is_private(key):
            scope = "private"
        else:
            scope = "shareable"
        rows.append(
            {
                "key": key,
                "name": persona.name,
                "role": persona.role,
                "scope": scope,
            }
        )
    return rows


def _memory_status() -> dict[str, Any]:
    from core.knowledge_base import default_knowledge_base_dir
    from core.knowledge_index import KnowledgeTextIndex
    from core.paths import memory_root_dir

    base = default_knowledge_base_dir()
    base_present = base.is_dir()
    try:
        index_present = bool(base_present and KnowledgeTextIndex(base).exists())
    except Exception:
        index_present = False
    return {
        "storage": {
            "present": bool(memory_root_dir().is_dir()),
            "schema_version": int(MEMORY_SCHEMA_VERSION),
        },
        "categories": [
            {"key": key, "durable": durable} for key, durable in _MEMORY_CATEGORIES
        ],
        "knowledge": {
            "base_present": bool(base_present),
            "index_present": index_present,
        },
        "access": {
            "owner_scoped_reads": "blocked_by_d07",
            "private_owner_excluded": True,
        },
    }


def _learning_status() -> dict[str, Any]:
    from core.learning_events import LEARNING_KINDS
    from core.learning_isolation import PRIVATE_OWNERS, SHAREABLE_OWNERS
    from core.learning_store import SCHEMA_VERSION
    from core.paths import learning_root_dir

    states = _feature_states()
    return {
        "storage": {
            "present": bool(learning_root_dir().is_dir()),
            "schema_version": int(SCHEMA_VERSION),
        },
        "kinds": [{"key": key} for key in LEARNING_KINDS],
        "training": {"state": _feature_state("training", states)},
        "privacy": {
            "shareable_owners": len(SHAREABLE_OWNERS),
            "private_owners": len(PRIVATE_OWNERS),
            "private_owner_excluded": True,
        },
        "aggregate": {
            "available": bool(SHAREABLE_OWNERS),
            "owner_scoped_reads": "blocked_by_d07",
        },
    }


def _studio_status() -> dict[str, Any]:
    rows: list[dict[str, str]] = []
    for key, feature in _STUDIO_SPECS:
        if key == "romance":
            state = "gated"
        elif key == "knowledge":
            state = "available"
        elif key == "scene" or key == "workplace":
            state = "available"
        else:
            state = _optional_feature_state(feature)
        rows.append({"key": key, "state": state, "feature": feature})
    return {"studios": rows}


def _conversation_status() -> dict[str, Any]:
    states = _feature_states()
    runtime_present = importlib.util.find_spec("llama_cpp") is not None
    local_keys = ("ultron", "vision", "banner", "natasha", "hakeem")
    local_available = any(states.get(key) == "available" for key in local_keys)
    if local_available:
        local_state = "available"
    elif runtime_present:
        local_state = "no_model"
    else:
        local_state = "runtime_missing"
    return {
        "services": [
            {
                "key": "grounded_answers",
                "state": "available",
                "owner_scoped": False,
                "blocked_by": "",
            },
            {
                "key": "local_model_answers",
                "state": local_state,
                "owner_scoped": False,
                "blocked_by": "",
            },
            {
                "key": "cloud_answers",
                "state": "approval_required",
                "owner_scoped": False,
                "blocked_by": "",
            },
            {
                "key": "message_submission",
                "state": "blocked",
                "owner_scoped": True,
                "blocked_by": BLOCKED_BY_D07,
            },
            {
                "key": "conversation_history",
                "state": "blocked",
                "owner_scoped": True,
                "blocked_by": BLOCKED_BY_D07,
            },
        ],
        "boundaries": {
            "token_in_react": False,
            "history_exposed": False,
            "owner_selected": False,
        },
    }


def _home_status(snapshot: Mapping[str, Any] | None = None) -> dict[str, Any]:
    characters = _public_characters()
    studios = _studio_status()["studios"]
    memory = _memory_status()
    learning = _learning_status()
    states = _feature_states()
    local_api = _local_api_status(snapshot)
    service_state = "connected" if local_api["running"] and local_api["ready"] else "unavailable"
    return {
        "app": app_info(),
        "local_api": local_api,
        "summaries": {
            "characters": {
                "total": len(characters),
                "shareable": sum(1 for row in characters if row["scope"] == "shareable"),
                "private": sum(1 for row in characters if row["scope"] == "private"),
                "project": sum(1 for row in characters if row["scope"] == "project"),
            },
            "memory_categories": len(memory["categories"]),
            "learning_kinds": len(learning["kinds"]),
            "studios": {
                "total": len(studios),
                "available": sum(1 for row in studios if row["state"] == "available"),
                "gated": sum(1 for row in studios if row["state"] == "gated"),
            },
            "features": {
                "available": sum(1 for state in states.values() if state == "available"),
                "total": len(_FEATURE_KEYS),
            },
        },
        "services": {"health": service_state, "readiness": service_state},
    }


def _settings_status(snapshot: Mapping[str, Any] | None = None) -> dict[str, Any]:
    from core.knowledge_base import default_knowledge_base_dir
    from core.paths import data_dir, learning_root_dir, memory_root_dir

    states = _feature_states()
    return {
        "app": app_info(),
        "local_api": _local_api_status(snapshot),
        "features": {
            "available": sum(1 for state in states.values() if state == "available"),
            "total": len(_FEATURE_KEYS),
        },
        "data": {
            "data_root_present": bool(data_dir().is_dir()),
            "memory_store_present": bool(memory_root_dir().is_dir()),
            "learning_store_present": bool(learning_root_dir().is_dir()),
            "knowledge_base_present": bool(default_knowledge_base_dir().is_dir()),
        },
    }


def _knowledge_search(query: str, limit: int) -> dict[str, Any]:
    """Search the shared project corpus, never an owner-scoped memory store."""
    from core.knowledge_base import default_knowledge_base_dir
    from core.knowledge_index import KnowledgeTextIndex

    base = default_knowledge_base_dir()
    if not base.is_dir():
        return {"query": query, "available": False, "results": []}
    index = KnowledgeTextIndex(base)
    if not index.exists():
        return {"query": query, "available": False, "results": []}
    rows: list[dict[str, Any]] = []
    for score, chunk in index.search(query, limit=limit):
        text = " ".join(str(chunk.text or "").split())
        if not text:
            continue
        rows.append(
            {
                "title": str(chunk.title or "Untitled")[:200],
                "snippet": text[:500],
                "source": str(chunk.source or "unknown")[:64],
                "category": str(chunk.category or "")[:64],
                "score": round(max(0.0, min(1.0, float(score))), 6),
            }
        )
    return {"query": query, "available": True, "results": rows}


def _curriculum_catalog() -> dict[str, Any]:
    """Read the shared curriculum seed, with no ontology or owner access."""
    from core.curriculum_knowledge import courses

    rows: list[dict[str, Any]] = []
    categories: dict[str, int] = {}
    for course in courses():
        rows.append(
            {
                "key": course.key,
                "label": course.label,
                "category": course.category,
                "concepts": len(course.concepts),
                "relations": len(course.relations),
            }
        )
        categories[course.category] = categories.get(course.category, 0) + 1
    return {
        "courses": rows,
        "categories": [
            {"label": label, "courses": count} for label, count in categories.items()
        ],
        "summary": {
            "courses": len(rows),
            "concepts": sum(int(row["concepts"]) for row in rows),
            "relations": sum(int(row["relations"]) for row in rows),
        },
    }


# ---------------------------------------------------------------- validators


def _valid_characters(value: object) -> list[dict[str, str]] | None:
    if not isinstance(value, (list, tuple)) or len(value) != len(_CATALOG_KEYS):
        return None
    rows: list[dict[str, str]] = []
    for expected, row in zip(_CATALOG_KEYS, value, strict=True):
        if not _is_exact(row, _CHARACTER_KEYS):
            return None
        assert isinstance(row, Mapping)
        if row.get("key") != expected:
            return None
        if not _is_text(row.get("name"), maximum=128):
            return None
        if not _is_text(row.get("role"), maximum=240):
            return None
        if row.get("scope") not in CHARACTER_SCOPES:
            return None
        rows.append(
            {
                "key": expected,
                "name": str(row["name"]),
                "role": str(row["role"]),
                "scope": str(row["scope"]),
            }
        )
    return rows


def _valid_memory(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _MEMORY_KEYS):
        return None
    assert isinstance(value, Mapping)
    storage = value.get("storage")
    if not _is_exact(storage, _MEMORY_STORAGE_KEYS):
        return None
    assert isinstance(storage, Mapping)
    if not _is_bool(storage.get("present")) or not _is_int(storage.get("schema_version")):
        return None
    categories = value.get("categories")
    if not isinstance(categories, (list, tuple)) or len(categories) != len(_MEMORY_CATEGORIES):
        return None
    for (expected, durable), row in zip(_MEMORY_CATEGORIES, categories, strict=True):
        if not _is_exact(row, _MEMORY_CATEGORY_KEYS):
            return None
        assert isinstance(row, Mapping)
        if row.get("key") != expected or row.get("durable") is not durable:
            return None
    knowledge = value.get("knowledge")
    if not _is_exact(knowledge, _MEMORY_KNOWLEDGE_KEYS):
        return None
    assert isinstance(knowledge, Mapping)
    if not all(_is_bool(knowledge.get(key)) for key in _MEMORY_KNOWLEDGE_KEYS):
        return None
    access = value.get("access")
    if not _is_exact(access, _MEMORY_ACCESS_KEYS):
        return None
    assert isinstance(access, Mapping)
    if access.get("owner_scoped_reads") != "blocked_by_d07":
        return None
    if access.get("private_owner_excluded") is not True:
        return None
    return dict(value)


def _valid_learning(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _LEARNING_KEYS):
        return None
    assert isinstance(value, Mapping)
    storage = value.get("storage")
    if not _is_exact(storage, _LEARNING_STORAGE_KEYS):
        return None
    assert isinstance(storage, Mapping)
    if not _is_bool(storage.get("present")) or not _is_int(storage.get("schema_version")):
        return None
    kinds = value.get("kinds")
    from core.learning_events import LEARNING_KINDS

    if not isinstance(kinds, (list, tuple)) or len(kinds) != len(LEARNING_KINDS):
        return None
    for expected, row in zip(LEARNING_KINDS, kinds, strict=True):
        if not _is_exact(row, _LEARNING_KIND_KEYS):
            return None
        assert isinstance(row, Mapping)
        if row.get("key") != expected:
            return None
    training = value.get("training")
    if not _is_exact(training, _LEARNING_TRAINING_KEYS):
        return None
    assert isinstance(training, Mapping)
    if training.get("state") not in FEATURE_STATES:
        return None
    privacy = value.get("privacy")
    if not _is_exact(privacy, _LEARNING_PRIVACY_KEYS):
        return None
    assert isinstance(privacy, Mapping)
    if not _is_int(privacy.get("shareable_owners"), maximum=32):
        return None
    if not _is_int(privacy.get("private_owners"), maximum=32):
        return None
    if privacy.get("private_owner_excluded") is not True:
        return None
    aggregate = value.get("aggregate")
    if not _is_exact(aggregate, _LEARNING_AGGREGATE_KEYS):
        return None
    assert isinstance(aggregate, Mapping)
    if not _is_bool(aggregate.get("available")):
        return None
    if aggregate.get("owner_scoped_reads") != "blocked_by_d07":
        return None
    return dict(value)


def _valid_studios(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _STUDIOS_KEYS):
        return None
    assert isinstance(value, Mapping)
    rows = value.get("studios")
    if not isinstance(rows, (list, tuple)) or len(rows) != len(_STUDIO_SPECS):
        return None
    for (expected, _feature), row in zip(_STUDIO_SPECS, rows, strict=True):
        if not _is_exact(row, _STUDIO_KEYS):
            return None
        assert isinstance(row, Mapping)
        if row.get("key") != expected:
            return None
        if row.get("state") not in STUDIO_STATES:
            return None
        if row.get("feature") not in _STUDIO_FEATURE_KEYS:
            return None
    return dict(value)


def _valid_conversation(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _CONVERSATION_KEYS):
        return None
    assert isinstance(value, Mapping)
    services = value.get("services")
    if not isinstance(services, (list, tuple)) or len(services) != len(_CONVERSATION_SERVICE_KEYS):
        return None
    for expected, row in zip(_CONVERSATION_SERVICE_KEYS, services, strict=True):
        if not _is_exact(row, _CONVERSATION_SERVICE_ROW_KEYS):
            return None
        assert isinstance(row, Mapping)
        if row.get("key") != expected:
            return None
        if row.get("state") not in CONVERSATION_STATES:
            return None
        if not _is_bool(row.get("owner_scoped")):
            return None
        if row.get("blocked_by") not in {"", BLOCKED_BY_D07}:
            return None
    boundaries = value.get("boundaries")
    if not _is_exact(boundaries, _CONVERSATION_BOUNDARY_KEYS):
        return None
    assert isinstance(boundaries, Mapping)
    if not all(_is_bool(boundaries.get(key)) for key in _CONVERSATION_BOUNDARY_KEYS):
        return None
    if any(boundaries.get(key) is not False for key in _CONVERSATION_BOUNDARY_KEYS):
        return None
    return dict(value)


def _valid_home(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _HOME_KEYS):
        return None
    assert isinstance(value, Mapping)
    if not _valid_app_info(value.get("app")) or not _valid_local_api(value.get("local_api")):
        return None
    summaries = value.get("summaries")
    if not _is_exact(summaries, _HOME_SUMMARY_KEYS):
        return None
    assert isinstance(summaries, Mapping)
    characters = summaries.get("characters")
    if not _is_exact(characters, _HOME_CHARACTER_SUMMARY_KEYS):
        return None
    assert isinstance(characters, Mapping)
    if not all(_is_int(characters.get(key), maximum=64) for key in _HOME_CHARACTER_SUMMARY_KEYS):
        return None
    if characters.get("total") != sum(
        int(characters.get(key, 0)) for key in ("shareable", "private", "project")
    ):
        return None
    if not _is_int(summaries.get("memory_categories"), maximum=16):
        return None
    if not _is_int(summaries.get("learning_kinds"), maximum=16):
        return None
    studios = summaries.get("studios")
    if not _is_exact(studios, _HOME_STUDIO_SUMMARY_KEYS):
        return None
    assert isinstance(studios, Mapping)
    if not all(_is_int(studios.get(key), maximum=64) for key in _HOME_STUDIO_SUMMARY_KEYS):
        return None
    features = summaries.get("features")
    if not _is_exact(features, _HOME_FEATURE_SUMMARY_KEYS):
        return None
    assert isinstance(features, Mapping)
    if not all(_is_int(features.get(key), maximum=64) for key in _HOME_FEATURE_SUMMARY_KEYS):
        return None
    if int(features.get("available", 0)) > int(features.get("total", 0)):
        return None
    services = value.get("services")
    if not _is_exact(services, frozenset({"health", "readiness"})):
        return None
    assert isinstance(services, Mapping)
    if any(services.get(key) not in SERVICE_STATES for key in ("health", "readiness")):
        return None
    return dict(value)


def _valid_settings(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _SETTINGS_KEYS):
        return None
    assert isinstance(value, Mapping)
    if not _valid_app_info(value.get("app")) or not _valid_local_api(value.get("local_api")):
        return None
    features = value.get("features")
    if not _is_exact(features, _SETTINGS_FEATURE_KEYS):
        return None
    assert isinstance(features, Mapping)
    if not all(_is_int(features.get(key), maximum=64) for key in _SETTINGS_FEATURE_KEYS):
        return None
    if int(features.get("available", 0)) > int(features.get("total", 0)):
        return None
    data = value.get("data")
    if not _is_exact(data, _SETTINGS_DATA_KEYS):
        return None
    assert isinstance(data, Mapping)
    if not all(_is_bool(data.get(key)) for key in _SETTINGS_DATA_KEYS):
        return None
    return dict(value)


def _is_score(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0.0 <= float(value) <= 1.0
    )


def _valid_knowledge_search(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _KNOWLEDGE_SEARCH_KEYS):
        return None
    assert isinstance(value, Mapping)
    if not _is_text(value.get("query"), maximum=120):
        return None
    if not _is_bool(value.get("available")):
        return None
    results = value.get("results")
    if not isinstance(results, (list, tuple)) or len(results) > 8:
        return None
    rows: list[dict[str, Any]] = []
    for row in results:
        if not _is_exact(row, _KNOWLEDGE_HIT_KEYS):
            return None
        assert isinstance(row, Mapping)
        if not _is_text(row.get("title"), maximum=200):
            return None
        if not _is_text(row.get("snippet"), maximum=500):
            return None
        if not _is_text(row.get("source"), maximum=64):
            return None
        if not _is_optional_text(row.get("category"), maximum=64):
            return None
        if not _is_score(row.get("score")):
            return None
        rows.append(dict(row))
    if not value.get("available") and rows:
        return None
    return {"query": str(value["query"]), "available": bool(value["available"]), "results": rows}


def _valid_curriculum(value: object) -> dict[str, Any] | None:
    if not _is_exact(value, _CURRICULUM_KEYS):
        return None
    assert isinstance(value, Mapping)
    courses = value.get("courses")
    if not isinstance(courses, (list, tuple)) or not 1 <= len(courses) <= 128:
        return None
    seen: set[str] = set()
    total_concepts = 0
    total_relations = 0
    for row in courses:
        if not _is_exact(row, _CURRICULUM_COURSE_KEYS):
            return None
        assert isinstance(row, Mapping)
        key = row.get("key")
        if not _is_text(key, maximum=64) or key in seen:
            return None
        if not _is_text(row.get("label"), maximum=128):
            return None
        if not _is_text(row.get("category"), maximum=64):
            return None
        if not _is_int(row.get("concepts"), maximum=1000):
            return None
        if not _is_int(row.get("relations"), maximum=1000):
            return None
        seen.add(str(key))
        total_concepts += int(row["concepts"])
        total_relations += int(row["relations"])
    categories = value.get("categories")
    if not isinstance(categories, (list, tuple)) or not 1 <= len(categories) <= 64:
        return None
    category_total = 0
    for row in categories:
        if not _is_exact(row, _CURRICULUM_CATEGORY_KEYS):
            return None
        assert isinstance(row, Mapping)
        if not _is_text(row.get("label"), maximum=64):
            return None
        if not _is_int(row.get("courses"), maximum=128):
            return None
        category_total += int(row["courses"])
    if category_total != len(courses):
        return None
    summary = value.get("summary")
    if not _is_exact(summary, _CURRICULUM_SUMMARY_KEYS):
        return None
    assert isinstance(summary, Mapping)
    if not _is_int(summary.get("courses"), maximum=128):
        return None
    if not _is_int(summary.get("concepts"), maximum=100_000):
        return None
    if not _is_int(summary.get("relations"), maximum=100_000):
        return None
    if summary.get("courses") != len(courses):
        return None
    if summary.get("concepts") != total_concepts:
        return None
    if summary.get("relations") != total_relations:
        return None
    return dict(value)


# ---------------------------------------------------------------- responses


def _response(
    request: object,
    *,
    operation: str,
    max_timeout_ms: int,
    label: str,
    provider: Callable[[], object],
    validator: Callable[[object], Any],
) -> tuple[int, dict[str, Any]]:
    _validated, request_id, code = validate_operation_request(
        request,
        operation=operation,
        max_timeout_ms=max_timeout_ms,
    )
    if _validated is None:
        message = (
            f"This bridge does not expose the requested operation; only {operation} is served here."
            if code == "UNSUPPORTED_OPERATION"
            else f"The desktop {label} request did not match DesktopOperationRequest.v1."
        )
        return 400, failure_response(
            operation=operation,
            request_id=request_id,
            category="invalid",
            code=code,
            message=message,
            retryable=False,
        )
    try:
        result = validator(provider())
    except Exception:
        return 503, failure_response(
            operation=operation,
            request_id=request_id,
            category="unavailable",
            code="UNAVAILABLE",
            message=f"The Python {label} read model could not be read.",
            retryable=True,
        )
    if result is None:
        return 502, failure_response(
            operation=operation,
            request_id=request_id,
            category="invalid",
            code="INVALID_RESPONSE",
            message=f"The Python {label} read model did not match its public contract.",
            retryable=False,
        )
    return 200, success_response(operation=operation, request_id=request_id, result=result)


def _snapshot(provider: Callable[[], object] | None) -> Mapping[str, Any] | None:
    if provider is None:
        return None
    try:
        value = provider()
    except Exception:
        return None
    return value if isinstance(value, Mapping) else None


def home_status_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
    snapshot_provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=HOME_STATUS_OPERATION,
        max_timeout_ms=HOME_STATUS_MAX_TIMEOUT_MS,
        label="home status",
        provider=provider or (lambda: _home_status(_snapshot(snapshot_provider))),
        validator=_valid_home,
    )


def conversation_status_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=CONVERSATION_STATUS_OPERATION,
        max_timeout_ms=CONVERSATION_STATUS_MAX_TIMEOUT_MS,
        label="conversation status",
        provider=provider or _conversation_status,
        validator=_valid_conversation,
    )


def memory_status_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=MEMORY_STATUS_OPERATION,
        max_timeout_ms=MEMORY_STATUS_MAX_TIMEOUT_MS,
        label="memory status",
        provider=provider or _memory_status,
        validator=_valid_memory,
    )


def learning_status_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=LEARNING_STATUS_OPERATION,
        max_timeout_ms=LEARNING_STATUS_MAX_TIMEOUT_MS,
        label="learning status",
        provider=provider or _learning_status,
        validator=_valid_learning,
    )


def characters_catalog_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=CHARACTERS_CATALOG_OPERATION,
        max_timeout_ms=CHARACTERS_CATALOG_MAX_TIMEOUT_MS,
        label="character catalog",
        provider=provider or _public_characters,
        validator=_valid_characters,
    )


def studios_status_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=STUDIOS_STATUS_OPERATION,
        max_timeout_ms=STUDIOS_STATUS_MAX_TIMEOUT_MS,
        label="studio status",
        provider=provider or _studio_status,
        validator=_valid_studios,
    )


def knowledge_search_response(
    request: object,
    *,
    provider: Callable[[str, int], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = validate_operation_request(
        request,
        operation=KNOWLEDGE_SEARCH_OPERATION,
        max_timeout_ms=KNOWLEDGE_SEARCH_MAX_TIMEOUT_MS,
        payload_keys=_KNOWLEDGE_SEARCH_PAYLOAD_KEYS,
    )
    if validated is None:
        message = (
            f"This bridge does not expose the requested operation; only {KNOWLEDGE_SEARCH_OPERATION} is served here."
            if code == "UNSUPPORTED_OPERATION"
            else "The desktop knowledge search request did not match DesktopOperationRequest.v1."
        )
        return 400, failure_response(
            operation=KNOWLEDGE_SEARCH_OPERATION,
            request_id=request_id,
            category="invalid",
            code=code,
            message=message,
            retryable=False,
        )
    payload = validated["payload"]
    raw_query = payload.get("query")
    query = raw_query.strip() if isinstance(raw_query, str) else ""
    limit = payload.get("limit")
    if not _is_text(query, maximum=120) or not _is_int(limit, minimum=1, maximum=8):
        return 400, failure_response(
            operation=KNOWLEDGE_SEARCH_OPERATION,
            request_id=request_id,
            category="invalid",
            code="INVALID_REQUEST",
            message="The knowledge search needs a query of 1-120 characters and a limit of 1-8.",
            retryable=False,
        )
    try:
        result = _valid_knowledge_search(
            (provider or _knowledge_search)(str(query), int(limit))
        )
    except Exception:
        return 503, failure_response(
            operation=KNOWLEDGE_SEARCH_OPERATION,
            request_id=request_id,
            category="unavailable",
            code="UNAVAILABLE",
            message="The shared knowledge corpus could not be searched.",
            retryable=True,
        )
    if result is None:
        return 502, failure_response(
            operation=KNOWLEDGE_SEARCH_OPERATION,
            request_id=request_id,
            category="invalid",
            code="INVALID_RESPONSE",
            message="The knowledge search result did not match its public contract.",
            retryable=False,
        )
    return 200, success_response(
        operation=KNOWLEDGE_SEARCH_OPERATION,
        request_id=request_id,
        result=result,
    )


def learning_curriculum_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=LEARNING_CURRICULUM_OPERATION,
        max_timeout_ms=LEARNING_CURRICULUM_MAX_TIMEOUT_MS,
        label="learning curriculum",
        provider=provider or _curriculum_catalog,
        validator=_valid_curriculum,
    )


def settings_status_response(
    request: object,
    *,
    provider: Callable[[], object] | None = None,
    snapshot_provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    return _response(
        request,
        operation=SETTINGS_STATUS_OPERATION,
        max_timeout_ms=SETTINGS_STATUS_MAX_TIMEOUT_MS,
        label="settings status",
        provider=provider or (lambda: _settings_status(_snapshot(snapshot_provider))),
        validator=_valid_settings,
    )


__all__ = [
    "CHARACTERS_CATALOG_MAX_TIMEOUT_MS",
    "CHARACTERS_CATALOG_OPERATION",
    "CHARACTERS_CATALOG_ROUTE",
    "CONVERSATION_STATUS_MAX_TIMEOUT_MS",
    "CONVERSATION_STATUS_OPERATION",
    "CONVERSATION_STATUS_ROUTE",
    "HOME_STATUS_MAX_TIMEOUT_MS",
    "HOME_STATUS_OPERATION",
    "HOME_STATUS_ROUTE",
    "KNOWLEDGE_SEARCH_MAX_TIMEOUT_MS",
    "KNOWLEDGE_SEARCH_OPERATION",
    "KNOWLEDGE_SEARCH_ROUTE",
    "LEARNING_CURRICULUM_MAX_TIMEOUT_MS",
    "LEARNING_CURRICULUM_OPERATION",
    "LEARNING_CURRICULUM_ROUTE",
    "LEARNING_STATUS_MAX_TIMEOUT_MS",
    "LEARNING_STATUS_OPERATION",
    "LEARNING_STATUS_ROUTE",
    "MEMORY_SCHEMA_VERSION",
    "MEMORY_STATUS_MAX_TIMEOUT_MS",
    "MEMORY_STATUS_OPERATION",
    "MEMORY_STATUS_ROUTE",
    "SETTINGS_STATUS_MAX_TIMEOUT_MS",
    "SETTINGS_STATUS_OPERATION",
    "SETTINGS_STATUS_ROUTE",
    "STUDIOS_STATUS_MAX_TIMEOUT_MS",
    "STUDIOS_STATUS_OPERATION",
    "STUDIOS_STATUS_ROUTE",
    "characters_catalog_response",
    "conversation_status_response",
    "home_status_response",
    "knowledge_search_response",
    "learning_curriculum_response",
    "learning_status_response",
    "memory_status_response",
    "settings_status_response",
    "studios_status_response",
]
