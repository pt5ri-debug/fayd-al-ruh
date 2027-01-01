"""The Romance Studio's model readiness controls (real backend, no weights)."""

from __future__ import annotations

import gc
import time
from pathlib import Path
from typing import cast

import pytest
from core.model_manager import OperationResult
from core.romance.routing import CompanionModelRouter, ModelHealth, ResolvedModel
from gui.romance import RomanceStudioService


class _FakeRouter:
    """A router with an honest health state and recording operations."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.loaded = False

    def choices(self) -> tuple[ResolvedModel, ...]:
        return (
            ResolvedModel(
                key="natasha-default",
                title="Companion model",
                engine="natasha",
                available=True,
                path=Path("/tmp/model.gguf"),
            ),
        )

    def health(self, key: str = "") -> ModelHealth:
        self.calls.append(("health", key))
        return ModelHealth(
            key=key or "natasha-default",
            ready=True,
            loaded=self.loaded,
            runtime="fayd-inprocess",
            detail="ready",
        )

    def load(self, key: str = "", *, settings=None) -> OperationResult:
        self.calls.append(("load", key))
        self.loaded = True
        return OperationResult(ok=True, operation="load", model_id=key, detail="loaded")

    def unload(self, key: str = "") -> OperationResult:
        self.calls.append(("unload", key))
        self.loaded = False
        return OperationResult(ok=True, operation="unload", model_id=key, detail="unloaded")

    def test(self, key: str = "", *, prompt: str = "") -> OperationResult:
        self.calls.append(("test", key))
        return OperationResult(ok=True, operation="test", model_id=key, detail="answered")


def test_the_service_reads_the_real_router_state(tmp_path: Path) -> None:
    router = _FakeRouter()
    service = RomanceStudioService(root=tmp_path, router=cast(CompanionModelRouter, router))
    health = service.model_health()
    assert health is not None
    assert health.ready is True
    assert health.loaded is False
    assert router.calls == [("health", "")]


def test_load_test_and_unload_go_through_the_router(tmp_path: Path) -> None:
    router = _FakeRouter()
    service = RomanceStudioService(root=tmp_path, router=cast(CompanionModelRouter, router))
    assert service.load_model("natasha-default").ok is True
    assert service.model_health().loaded is True
    assert service.test_model("natasha-default").ok is True
    assert service.unload_model("natasha-default").ok is True
    assert service.model_health().loaded is False
    assert [name for name, _ in router.calls] == ["load", "health", "test", "unload", "health"]


def test_a_router_that_reports_no_model_is_honest(tmp_path: Path) -> None:
    class Missing(_FakeRouter):
        def health(self, key: str = "") -> ModelHealth:
            return ModelHealth(
                key=key or "natasha-default",
                ready=False,
                detail="not installed",
                hint="download it in the Model Manager",
            )

    service = RomanceStudioService(
        root=tmp_path, router=cast(CompanionModelRouter, Missing())
    )
    health = service.model_health()
    assert health is not None
    assert health.ready is False
    assert "download" in health.hint


def test_the_cli_drives_the_same_service(tmp_path: Path, monkeypatch, capsys) -> None:
    import cli.romance as cli

    router = _FakeRouter()
    service = RomanceStudioService(root=tmp_path, router=cast(CompanionModelRouter, router))
    monkeypatch.setattr(cli, "_service", lambda _args: service)
    code = cli.main(["--data-root", str(tmp_path), "model", "--check", "--json"])
    assert code == 0
    output = capsys.readouterr().out
    assert '"ready": true' in output
    code = cli.main(["--data-root", str(tmp_path), "model", "--load", "--json"])
    assert code == 0
    assert service.model_health().loaded is True


def _display_available() -> bool:
    try:
        import tkinter as tk

        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


def _wait(root, predicate, *, timeout: float = 10.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        root.update()
        time.sleep(0.01)
    return predicate()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_the_window_shows_the_state_and_loads_the_model(tmp_path: Path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.romance_dialog import RomanceStudioDialog

    router = _FakeRouter()
    service = RomanceStudioService(root=tmp_path, router=cast(CompanionModelRouter, router))
    root = tk.Tk()
    root.withdraw()
    dialog = RomanceStudioDialog(
        root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
    )
    try:
        root.update()
        assert "ready" in dialog._model_health.cget("text").lower()
        dialog._on_model_load()
        assert _wait(root, lambda: not dialog._busy)
        assert "loaded" in dialog._model_health.cget("text").lower()
        assert ("load", "natasha-default") in router.calls
    finally:
        root.destroy()
        gc.collect()
