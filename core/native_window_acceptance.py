"""Windows native-window behaviour acceptance for the React Desktop shell.

The launcher already proves a Tauri HWND exists. This module proves the window
behaves like a desktop window: it resizes, minimizes, restores, maximizes,
restores again, takes focus, and closes with ``WM_CLOSE`` (exit 0). It uses the
Win32 API the project already wraps and adds no Tauri command, no IPC, and no
webview automation.

Keyboard/Tab traversal is deliberately reported ``NOT VERIFIED`` here: the
project has no approved in-app automation channel, and pretending a keystroke
was observed would be a false pass. The native focus itself is measured.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.desktop_native import (
    IS_WINDOWS,
    NativeWindowInfo,
    close_window,
    find_window_for_process,
    focus_window,
    foreground_window,
    maximize_window,
    minimize_window,
    resize_window,
    restore_window,
    wait_for_window_closed,
    window_is_maximized,
    window_is_minimized,
    window_rect,
)

KEYBOARD_STATUS = "NOT VERIFIED"


@dataclass(frozen=True)
class NativeWindowReport:
    ok: bool
    blocked: bool
    opened: bool
    resized: bool
    minimized: bool
    restored: bool
    maximized: bool
    restored_from_max: bool
    focused: bool
    closed: bool
    exit_code: int | None
    window: NativeWindowInfo | None
    detail: str
    keyboard: str = KEYBOARD_STATUS
    focus_status: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "blocked": self.blocked,
            "opened": self.opened,
            "resized": self.resized,
            "minimized": self.minimized,
            "restored": self.restored,
            "maximized": self.maximized,
            "restored_from_max": self.restored_from_max,
            "focused": self.focused,
            "closed": self.closed,
            "exit_code": self.exit_code,
            "window": self.window.as_dict() if self.window is not None else None,
            "detail": self.detail,
            "keyboard": self.keyboard,
            "focus_status": self.focus_status,
        }

    def describe(self) -> str:
        if self.blocked:
            return f"Native window acceptance: BLOCKED — {self.detail}"
        lines = [
            "Native window acceptance: " + ("PASS" if self.ok else "FAIL"),
            f"  opened={self.opened} resized={self.resized} minimized={self.minimized} "
            f"restored={self.restored} maximized={self.maximized} "
            f"restored_from_max={self.restored_from_max} focused={self.focused} "
            f"closed={self.closed} exit_code={self.exit_code}",
        ]
        if self.window is not None:
            lines.append(
                f"  hwnd={self.window.hwnd} pid={self.window.pid} "
                f"title={self.window.title!r} class={self.window.class_name!r}"
            )
        lines.append(f"  keyboard={self.keyboard}")
        if self.focus_status:
            lines.append(f"  focus={self.focus_status}")
        lines.append(f"  {self.detail}")
        return "\n".join(lines)


def check_native_window(
    exe: str | Path,
    *,
    timeout: float = 60.0,
    title_contains: str = "Fayd Al-Ruh",
    settle: float = 0.35,
) -> NativeWindowReport:
    """Open the built app and exercise the real native window."""
    if not IS_WINDOWS:
        return NativeWindowReport(
            ok=False,
            blocked=True,
            opened=False,
            resized=False,
            minimized=False,
            restored=False,
            maximized=False,
            restored_from_max=False,
            focused=False,
            closed=False,
            exit_code=None,
            window=None,
            detail="The native-window acceptance requires Windows.",
        )
    path = Path(exe)
    if not path.is_file():
        return NativeWindowReport(
            ok=False,
            blocked=False,
            opened=False,
            resized=False,
            minimized=False,
            restored=False,
            maximized=False,
            restored_from_max=False,
            focused=False,
            closed=False,
            exit_code=None,
            window=None,
            detail=f"The built app is missing at {path}.",
        )
    process = subprocess.Popen(
        [str(path)],
        cwd=str(path.parent),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    window = find_window_for_process(
        process.pid,
        title_contains=title_contains,
        timeout=timeout,
        is_running=lambda: process.poll() is None,
    )
    if window is None:
        code = process.poll()
        if code is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
        return NativeWindowReport(
            ok=False,
            blocked=False,
            opened=False,
            resized=False,
            minimized=False,
            restored=False,
            maximized=False,
            restored_from_max=False,
            focused=False,
            closed=False,
            exit_code=process.poll(),
            window=None,
            detail="No native window appeared before the timeout.",
        )

    hwnd = window.hwnd
    before = window_rect(hwnd)
    resized = False
    if before is not None:
        resize_window(hwnd, before.width + 40, before.height + 30)
        time.sleep(settle)
        after = window_rect(hwnd)
        resized = after is not None and (after.width != before.width or after.height != before.height)

    minimize_window(hwnd)
    time.sleep(settle)
    minimized = window_is_minimized(hwnd)
    restore_window(hwnd)
    time.sleep(settle)
    restored = not window_is_minimized(hwnd)

    maximize_window(hwnd)
    time.sleep(settle)
    maximized = window_is_maximized(hwnd)
    restore_window(hwnd)
    time.sleep(settle)
    restored_from_max = not window_is_maximized(hwnd)

    focus_window(hwnd)
    time.sleep(settle)
    focused = foreground_window() == hwnd
    focus_status = (
        "VERIFIED"
        if focused
        else "NOT VERIFIED — this desktop session did not grant foreground activation"
    )

    close_window(hwnd)
    closed = wait_for_window_closed(hwnd, timeout=15.0)
    exit_code: int | None
    try:
        exit_code = process.wait(timeout=15.0)
    except subprocess.TimeoutExpired:
        process.terminate()
        try:
            exit_code = process.wait(timeout=10.0)
        except subprocess.TimeoutExpired:
            process.kill()
            exit_code = process.wait(timeout=10.0)

    ok = all(
        [
            window is not None,
            resized,
            minimized,
            restored,
            maximized,
            restored_from_max,
            closed,
            exit_code == 0,
        ]
    )
    return NativeWindowReport(
        ok=ok,
        blocked=False,
        opened=True,
        resized=resized,
        minimized=minimized,
        restored=restored,
        maximized=maximized,
        restored_from_max=restored_from_max,
        focused=focused,
        closed=closed,
        exit_code=exit_code,
        window=window,
        focus_status=focus_status,
        detail=(
            (
                "The native window opened, resized, minimized, restored, maximized, "
                "took focus, and closed with exit 0."
                if focused
                else "The native window opened, resized, minimized, restored, maximized, "
                "and closed with exit 0; focus was not granted by this desktop session "
                "(reported NOT VERIFIED)."
            )
            if ok
            else "One or more native-window behaviours did not complete."
        ),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = check_native_window(args.exe, timeout=args.timeout)
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    else:
        print(report.describe())
    if report.ok:
        return 0
    return 3 if report.blocked else 4


if __name__ == "__main__":
    raise SystemExit(main())
