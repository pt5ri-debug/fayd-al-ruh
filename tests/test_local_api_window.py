"""Phase 4B GUI: the local API window, skipped without a display."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest

from tests.test_gui_design import _display_available


def _wait_for(predicate, root, timeout: float = 8.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root.update()
        if predicate():
            return
        time.sleep(0.03)
    raise AssertionError("condition was not met before the timeout")


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_shows_status_and_starts_and_stops_the_service(tmp_path: Path) -> None:
    import tkinter as tk

    from api.lifecycle import ApiLifecycleManager
    from api.settings import ApiSettings, ApiSettingsStore
    from gui.api import LocalApiService
    from gui.api_dialog import LocalApiDialog
    from gui.app import DARK_THEME

    root = tk.Tk()
    manager = ApiLifecycleManager(
        ApiSettings(enabled=True, port=0),
        data_root=tmp_path,
        settings_store=ApiSettingsStore(tmp_path),
    )
    manager.provision_token()
    dialog = LocalApiDialog(
        root,
        LocalApiService(manager),
        theme=DARK_THEME,
        font="DejaVu Sans",
        mono="DejaVu Sans Mono",
    )
    try:
        root.update()
        assert "stopped" in dialog._status_label.cget("text")
        dialog._on_start()
        _wait_for(lambda: not dialog._busy, root)
        root.update()
        assert manager.running
        assert "running" in dialog._status_label.cget("text")
        # A second click cannot create a second server.
        dialog._on_start()
        _wait_for(lambda: not dialog._busy, root)
        assert sum(t.name == "fayd-local-api" for t in threading.enumerate()) == 1
        dialog._on_stop()
        _wait_for(lambda: not dialog._busy, root)
        root.update()
        assert not manager.running
        assert "stopped" in dialog._status_label.cget("text")
    finally:
        manager.stop()
        dialog._close()
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_reports_a_startup_failure_without_leaving_a_server(tmp_path: Path) -> None:
    import socket
    import tkinter as tk

    from api.lifecycle import ApiLifecycleManager
    from api.settings import ApiSettings, ApiSettingsStore
    from gui.api import LocalApiService
    from gui.api_dialog import LocalApiDialog
    from gui.app import DARK_THEME

    occupied = socket.socket()
    occupied.bind(("127.0.0.1", 0))
    occupied.listen(1)
    port = occupied.getsockname()[1]
    root = tk.Tk()
    manager = ApiLifecycleManager(
        ApiSettings(enabled=True, port=port),
        data_root=tmp_path,
        settings_store=ApiSettingsStore(tmp_path),
    )
    manager.provision_token()
    dialog = LocalApiDialog(
        root,
        LocalApiService(manager),
        theme=DARK_THEME,
        font="DejaVu Sans",
        mono="DejaVu Sans Mono",
    )
    try:
        root.update()
        dialog._on_start()
        _wait_for(lambda: not dialog._busy, root)
        root.update()
        assert not manager.running
        assert dialog._message.cget("text")
        assert "could not" in dialog._message.cget("text").lower()
    finally:
        occupied.close()
        manager.stop()
        dialog._close()
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_provisions_a_token_without_showing_it(tmp_path: Path, monkeypatch) -> None:
    import tkinter as tk

    from api.lifecycle import ApiLifecycleManager
    from api.settings import ApiSettings, ApiSettingsStore
    from gui.api import LocalApiService
    from gui.api_dialog import LocalApiDialog
    from gui.app import DARK_THEME

    root = tk.Tk()
    manager = ApiLifecycleManager(
        ApiSettings(enabled=True, port=0),
        data_root=tmp_path,
        settings_store=ApiSettingsStore(tmp_path),
    )
    dialog = LocalApiDialog(
        root,
        LocalApiService(manager),
        theme=DARK_THEME,
        font="DejaVu Sans",
        mono="DejaVu Sans Mono",
    )
    try:
        root.update()
        assert str(dialog._start_button.cget("state")) == "disabled"
        monkeypatch.setattr("gui.api_dialog.messagebox.askyesno", lambda *a, **k: True)
        dialog._on_provision()
        _wait_for(lambda: not dialog._busy, root)
        root.update()
        token = json.loads(
            (tmp_path / "local_api" / "token.json").read_text(encoding="utf-8")
        )["token"]
        assert token not in dialog._message.cget("text")
        assert str(dialog._start_button.cget("state")) == "normal"
    finally:
        manager.stop()
        dialog._close()
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_rotates_the_token_without_showing_it(tmp_path: Path, monkeypatch) -> None:
    import tkinter as tk

    from api.lifecycle import ApiLifecycleManager
    from api.settings import ApiSettings, ApiSettingsStore
    from gui.api import LocalApiService
    from gui.api_dialog import LocalApiDialog
    from gui.app import DARK_THEME

    root = tk.Tk()
    manager = ApiLifecycleManager(
        ApiSettings(enabled=True, port=0),
        data_root=tmp_path,
        settings_store=ApiSettingsStore(tmp_path),
    )
    dialog = LocalApiDialog(
        root,
        LocalApiService(manager),
        theme=DARK_THEME,
        font="DejaVu Sans",
        mono="DejaVu Sans Mono",
    )
    try:
        root.update()
        monkeypatch.setattr("gui.api_dialog.messagebox.askyesno", lambda *a, **k: True)
        dialog._on_rotate()
        _wait_for(lambda: not dialog._busy, root)
        root.update()
        token_path = tmp_path / "local_api" / "token.json"
        assert token_path.is_file()
        token = json.loads(token_path.read_text(encoding="utf-8"))["token"]
        assert token not in dialog._message.cget("text")
        assert token not in dialog._status_label.cget("text")
        assert "rotated" in dialog._message.cget("text").lower()
    finally:
        manager.stop()
        dialog._close()
        root.destroy()
