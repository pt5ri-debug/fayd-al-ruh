"""The local HTTP API boundary for the Unified Memory API.

Phase 4A is a thin, loopback-only service over :mod:`core.memory_api`. The
package imports no storage module, opens no socket at import time, and never
starts a server unless a caller explicitly constructs and starts
:class:`~api.server.LocalApiServer`.
"""

from __future__ import annotations

from api.authentication import (
    ApiToken,
    AuthenticationError,
    TokenStatus,
    TokenStore,
    TokenStoreError,
)
from api.config import ApiConfig, ApiConfigError
from api.lifecycle import (
    ApiLifecycleError,
    ApiLifecycleManager,
    ApiLifecycleState,
    ApiStatus,
    ApiValidation,
)
from api.server import LocalApiServer
from api.settings import ApiSettings, ApiSettingsError, ApiSettingsStore

__all__ = [
    "ApiConfig",
    "ApiConfigError",
    "ApiLifecycleError",
    "ApiLifecycleManager",
    "ApiLifecycleState",
    "ApiSettings",
    "ApiSettingsError",
    "ApiSettingsStore",
    "ApiStatus",
    "ApiToken",
    "ApiValidation",
    "AuthenticationError",
    "LocalApiServer",
    "TokenStatus",
    "TokenStore",
    "TokenStoreError",
]
