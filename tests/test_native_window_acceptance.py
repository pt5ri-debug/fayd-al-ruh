"""Tests for the Windows native-window acceptance."""

from __future__ import annotations

from pathlib import Path

import pytest
from core.desktop_native import (
    IS_WINDOWS,
    focus_window,
    foreground_window,
    maximize_window,
    minimize_window,
    resize_window,
    restore_window,
    window_is_maximized,
    window_is_minimized,
    window_rect,
)
from core.native_window_acceptance import (
    KEYBOARD_STATUS,
    NativeWindowReport,
    check_native_window,
)


def test_a_non_windows_host_is_blocked_honestly() -> None:
    if IS_WINDOWS:
        pytest.skip("this negative control is for a non-Windows host")
    report = check_native_window(Path("does-not-exist.exe"))
    assert report.blocked
    assert not report.ok
    assert "requires Windows" in report.detail
    assert report.keyboard == KEYBOARD_STATUS


def test_the_report_is_json_ready() -> None:
    report = NativeWindowReport(
        ok=True,
        blocked=False,
        opened=True,
        resized=True,
        minimized=True,
        restored=True,
        maximized=True,
        restored_from_max=True,
        focused=True,
        closed=True,
        exit_code=0,
        window=None,
        detail="ok",
    )
    payload = report.as_dict()
    assert payload["ok"] is True
    assert payload["keyboard"] == KEYBOARD_STATUS
    assert "PASS" in report.describe()


def test_native_helpers_are_honest_off_windows() -> None:
    if IS_WINDOWS:
        pytest.skip("this negative control is for a non-Windows host")
    assert window_rect(1) is None
    assert resize_window(1, 100, 100) is False
    assert minimize_window(1) is False
    assert maximize_window(1) is False
    assert restore_window(1) is False
    assert window_is_minimized(1) is False
    assert window_is_maximized(1) is False
    assert focus_window(1) is False
    assert foreground_window() == 0


def test_keyboard_is_not_claimed_as_verified() -> None:
    assert KEYBOARD_STATUS == "NOT VERIFIED"
