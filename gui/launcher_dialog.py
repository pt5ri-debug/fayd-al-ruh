"""The Unified Launcher window.

One window shows the three interfaces -- Tkinter Desktop, React Web, and React
Desktop -- with their real state on this machine, and starts or stops each one
**independently**. A surface that cannot start is reported with its next step;
the others keep running.

It is a thin view over :class:`gui.launcher.LauncherService`, the same service the
CLI drives, so the window and ``python -m cli launcher`` can never disagree. The
window never enables the Local API and never stops a process the launcher did not
start.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable
from functools import partial
from typing import Any, Literal

from core.application_launcher import (
    STATE_FAILED,
    STATE_RUNNING,
    STATE_UNAVAILABLE,
    SURFACE_KEYS,
)
from core.best_effort import best_effort

from gui.components import DialogHeader, button
from gui.launcher import LauncherService
from gui.typography import resolve
from gui.window_controls import apply_window_geometry

TITLE = "Unified Launcher"
SUBTITLE = (
    "Tkinter, React Web, and React Desktop stay independent. Start one, two, or "
    "all three; a failure in one never stops another."
)
HONESTY_LINE = (
    "The launcher manages process lifecycles only. It never enables or provisions "
    "the Local API, and it stops only the processes it started itself."
)

DEFAULT_WIDTH = 980
DEFAULT_HEIGHT = 640
MIN_WIDTH = 760
MIN_HEIGHT = 520

_STATE_TITLES = {
    "stopped": "Stopped",
    "running": "Running",
    "starting": "Starting",
    "exited": "Exited",
    "failed": "Failed",
    "unavailable": "Unavailable",
}


class LauncherDialog:
    """The one window that runs the three interfaces side by side."""

    def __init__(
        self,
        parent: tk.Tk | tk.Toplevel,
        service: LauncherService,
        *,
        theme: Any,
        font: str,
        mono: str,
        overrides: object | None = None,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        self.service = service
        self.theme = theme
        self.font = font
        self.mono = mono
        self._overrides = overrides
        self._type = resolve(parent, ui_family=font, mono_family=mono, overrides=overrides)
        self._on_close = on_close
        self._closed = False
        self._busy = False
        self._queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self._cards: dict[str, dict[str, Any]] = {}

        self.window = tk.Toplevel(parent)
        self.window.title(TITLE)
        self.window.configure(bg=theme.base)
        self._fit = apply_window_geometry(
            self.window,
            DEFAULT_WIDTH,
            DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
        )
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self._close)
        self._build()
        self._refresh()
        self.window.after(120, self._drain)

    # -- layout -----------------------------------------------------------

    def _build(self) -> None:
        theme = self.theme
        DialogHeader(
            self.window,
            title=TITLE,
            subtitle="Three independent interfaces, one lifecycle owner.",
            eyebrow="Runtime",
            icon="\u23fb",
            accent=True,
            theme=theme,
            typography=self._type,
            on_close=self._close,
        )

        body = tk.Frame(self.window, bg=theme.base)
        body.pack(fill="both", expand=True, padx=22, pady=16)

        tk.Label(
            body,
            text=SUBTITLE,
            bg=theme.base,
            fg=theme.text_dim,
            font=self._type.font("body"),
            justify="left",
            anchor="w",
            wraplength=880,
        ).pack(fill="x")

        actions = tk.Frame(body, bg=theme.base)
        actions.pack(fill="x", pady=(14, 10))
        self._start_all = button(
            actions,
            "Start all available",
            lambda: self._start_many(SURFACE_KEYS),
            theme=theme,
            typography=self._type,
            variant="primary",
        )
        self._start_all.pack(side="left")
        self._stop_all = button(
            actions,
            "Stop everything this launcher started",
            self._stop_all_surfaces,
            theme=theme,
            typography=self._type,
        )
        self._stop_all.pack(side="left", padx=(8, 0))

        cards = tk.Frame(body, bg=theme.base)
        cards.pack(fill="both", expand=True)
        for key in SURFACE_KEYS:
            self._build_card(cards, key)

        tk.Label(
            body,
            text=HONESTY_LINE,
            bg=theme.base,
            fg=theme.text_dim,
            font=self._type.font("sm"),
            justify="left",
            anchor="w",
            wraplength=880,
        ).pack(fill="x", pady=(10, 0))

    def _build_card(self, parent: tk.Frame, key: str) -> None:
        theme = self.theme
        spec = self.service.spec(key)
        card = tk.Frame(
            parent,
            bg=theme.surface,
            highlightbackground=theme.border_subtle,
            highlightthickness=1,
        )
        card.pack(fill="x", pady=5)
        left = tk.Frame(card, bg=theme.surface)
        left.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        tk.Label(
            left,
            text=spec.title,
            bg=theme.surface,
            fg=theme.foreground,
            font=self._type.font("heading4", weight="bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            left,
            text=spec.summary,
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("sm"),
            anchor="w",
            justify="left",
            wraplength=620,
        ).pack(fill="x", pady=(2, 0))
        detail = tk.Label(
            left,
            text="",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("sm"),
            anchor="w",
            justify="left",
            wraplength=620,
        )
        detail.pack(fill="x", pady=(6, 0))

        right = tk.Frame(card, bg=theme.surface)
        right.pack(side="right", padx=16, pady=12)
        state = tk.Label(
            right,
            text="",
            bg=theme.surface,
            fg=theme.text_dim,
            font=self._type.font("sm", weight="bold"),
        )
        state.pack(anchor="e")
        controls = tk.Frame(right, bg=theme.surface)
        controls.pack(anchor="e", pady=(8, 0))
        start = button(
            controls,
            "Start",
            partial(self._start_many, (key,)),
            theme=theme,
            typography=self._type,
            variant="primary",
            small=True,
        )
        start.pack(side="left")
        stop = button(
            controls,
            "Stop",
            partial(self._stop_surface, key),
            theme=theme,
            typography=self._type,
            small=True,
        )
        stop.pack(side="left", padx=(6, 0))

        self._cards[key] = {
            "card": card,
            "state": state,
            "detail": detail,
            "start": start,
            "stop": stop,
        }

    # -- actions ----------------------------------------------------------

    def _start_many(self, keys: tuple[str, ...]) -> None:
        if self._busy:
            return
        self._busy = True
        self._set_busy(True)

        def work() -> None:
            report = None
            with best_effort("start the launcher surfaces"):
                report = self.service.start_all(list(keys))
                report = self.service.wait_for_ready(list(keys))
            self._post(lambda: self._after_action(report))

        threading.Thread(target=work, name="fayd-launcher-start", daemon=True).start()

    def _stop_surface(self, key: str) -> None:
        if self._busy:
            return
        self._busy = True
        self._set_busy(True)

        def work() -> None:
            with best_effort("stop a launcher surface"):
                self.service.stop(key)
            self._post(self._after_action)

        threading.Thread(target=work, name="fayd-launcher-stop", daemon=True).start()

    def _stop_all_surfaces(self) -> None:
        if self._busy:
            return
        self._busy = True
        self._set_busy(True)

        def work() -> None:
            with best_effort("stop every launcher surface"):
                self.service.stop_all()
            self._post(self._after_action)

        threading.Thread(target=work, name="fayd-launcher-stop-all", daemon=True).start()

    def _post(self, callback: Callable[[], None]) -> None:
        self._queue.put(callback)

    def _drain(self) -> None:
        if self._closed:
            return
        while True:
            try:
                callback = self._queue.get_nowait()
            except queue.Empty:
                break
            with best_effort("apply a launcher result"):
                callback()
        self.window.after(120, self._drain)

    def _after_action(self, _report: object | None = None) -> None:
        if self._closed:
            # A worker may finish after the window closed; stop what it started.
            with best_effort("stop a surface started after the window closed"):
                self.service.shutdown()
            return
        self._busy = False
        self._set_busy(False)
        self._refresh()

    def _set_busy(self, busy: bool) -> None:
        state: Literal["normal", "disabled"] = "disabled" if busy else "normal"
        for card in self._cards.values():
            card["start"].configure(state=state)
            card["stop"].configure(state=state)
        self._start_all.configure(state=state)
        self._stop_all.configure(state=state)

    # -- state ------------------------------------------------------------

    def _refresh(self) -> None:
        if self._closed:
            return
        report = self.service.statuses()
        for status in report.statuses:
            card = self._cards.get(status.key)
            if card is None:
                continue
            label = _STATE_TITLES.get(status.state, status.state)
            if status.running:
                label = "Ready" if status.ready else "Running (not ready)"
            card["state"].configure(
                text=label,
                fg=self._state_colour(status.state),
            )
            detail = status.detail
            if status.url:
                detail = f"{detail}\n{status.url}"
            card["detail"].configure(text=detail)
            card["start"].configure(
                state="normal" if status.available and not status.running else "disabled"
            )
            card["stop"].configure(state="normal" if status.owned else "disabled")
        self._start_all.configure(
            state="normal" if any(status.available for status in report.statuses) else "disabled"
        )
        self._stop_all.configure(
            state="normal" if any(status.owned for status in report.statuses) else "disabled"
        )

    def _state_colour(self, state: str) -> str:
        if state == STATE_RUNNING:
            return self.theme.success
        if state == STATE_FAILED:
            return self.theme.danger
        if state == STATE_UNAVAILABLE:
            return self.theme.text_secondary
        return self.theme.text_dim

    # -- live restyle -----------------------------------------------------

    def retheme(self, theme: Any) -> None:
        """Rebuild in place for a new appearance (the main window's switch)."""
        if self._closed:
            return
        self.theme = theme
        self._rebuild()

    def retype(self, overrides: object | None, _list_overrides: object | None = None) -> None:
        """Rebuild in place for a new font/paragraph profile."""
        if self._closed:
            return
        self._overrides = overrides
        self._type = resolve(
            self.window,
            ui_family=self.font,
            mono_family=self.mono,
            overrides=overrides,
        )
        self._rebuild()

    def _rebuild(self) -> None:
        for child in self.window.winfo_children():
            child.destroy()
        self._cards.clear()
        self._build()
        self._refresh()

    # -- close ------------------------------------------------------------

    def _close(self) -> None:
        if self._closed:
            return
        self._closed = True
        with best_effort("stop the launcher's surfaces on close"):
            self.service.shutdown()
        try:
            self.window.destroy()
        finally:
            if self._on_close is not None:
                self._on_close()
