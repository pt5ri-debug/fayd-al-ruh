"""The Tk-free service behind the Unified Launcher window and the CLI.

It is a thin facade over :class:`core.application_launcher.UnifiedLauncher`, so
the window, the CLI, and any future surface share one lifecycle engine. Nothing
here starts the Local API, and nothing here stops a process the launcher did not
start.
"""

from __future__ import annotations

from core.application_launcher import (
    SURFACE_KEYS,
    SURFACE_SPECS,
    LauncherReport,
    SurfaceSpec,
    SurfaceStatus,
    UnifiedLauncher,
)


class LauncherService:
    """One launcher instance, with the operations a window needs."""

    def __init__(self, launcher: UnifiedLauncher | None = None) -> None:
        self._launcher = launcher or UnifiedLauncher()

    @property
    def launcher(self) -> UnifiedLauncher:
        return self._launcher

    @staticmethod
    def surface_keys() -> tuple[str, ...]:
        return SURFACE_KEYS

    @staticmethod
    def spec(key: str) -> SurfaceSpec:
        return SURFACE_SPECS[key]

    def statuses(self) -> LauncherReport:
        return self._launcher.statuses()

    def status(self, key: str) -> SurfaceStatus:
        return self._launcher.status(key)

    def start(self, key: str) -> SurfaceStatus:
        return self._launcher.start(key)

    def stop(self, key: str) -> bool:
        return self._launcher.stop(key)

    def start_all(self, keys: list[str] | None = None) -> LauncherReport:
        return self._launcher.start_all(keys)

    def stop_all(self) -> tuple[str, ...]:
        return self._launcher.stop_all()

    def wait_for_ready(
        self,
        keys: list[str] | None = None,
        *,
        timeout: float = 30.0,
    ) -> LauncherReport:
        return self._launcher.wait_for_ready(keys, timeout=timeout)

    def shutdown(self) -> None:
        self._launcher.shutdown()

    def rows(self) -> list[dict[str, object]]:
        return [
            {
                "key": status.key,
                "title": status.title,
                "state": status.state,
                "detail": status.detail,
                "available": status.available,
                "owned": status.owned,
                "url": status.url,
                "ready": status.ready,
                "evidence": status.evidence,
            }
            for status in self.statuses().statuses
        ]
