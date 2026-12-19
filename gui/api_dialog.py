"""The local API operational window.

A small, explicit surface over :class:`gui.api.LocalApiService`: it shows the
sanitized status, lets the user enable/disable the service, start/stop/restart
it, and rotate the bearer token. It never displays a token or a token path.

Lifecycle work runs on a worker thread and its result is handed back through a
queue the UI thread drains, because Tk is not thread-safe. The window keeps no
server of its own; the main window owns the one manager and stops it on exit.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox
from typing import Any

from gui.components import DialogHeader, button
from gui.dialog_base import ThemedDialog
from gui.typography import resolve
from gui.window_controls import apply_window_geometry

TITLE = "Local API"
SUBTITLE = (
    "A loopback-only HTTP interface over the Unified Memory API. It is disabled "
    "by default and never starts when the program opens."
)
HONESTY_LINE = (
    "The token is shown only in its private file; this window reports whether it "
    "exists and is secure, never its value. Starting and stopping run in the "
    "background so the window stays responsive."
)
DEFAULT_WIDTH = 760
DEFAULT_HEIGHT = 520
MIN_WIDTH = 620
MIN_HEIGHT = 430


class LocalApiDialog(ThemedDialog):
    """One window for the local API's lifecycle and status."""

    def __init__(
        self,
        parent: tk.Tk | tk.Toplevel,
        service: Any,
        *,
        theme: Any,
        font: str,
        mono: str,
        overrides: object | None = None,
        list_overrides: object | None = None,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        self.service = service
        self.theme = theme
        self.font = font
        self.mono = mono
        self._type = resolve(parent, ui_family=font, mono_family=mono, overrides=overrides)
        self._overrides = overrides
        self._list_overrides = list_overrides
        self._on_close = on_close
        self._busy = False
        self._closed = False
        self._pump_after: str | None = None
        self._results: queue.Queue[tuple[Callable[[Any, Exception | None], None], Any, Exception | None]] = queue.Queue()
        self._enabled_var = tk.BooleanVar(value=False)

        self.window = tk.Toplevel(parent)
        self.window.title(TITLE)
        self.window.configure(bg=theme.base)
        self._window_fit = apply_window_geometry(
            self.window, DEFAULT_WIDTH, DEFAULT_HEIGHT, min_width=MIN_WIDTH, min_height=MIN_HEIGHT
        )
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self._close)
        self._themed_build()

    # -- layout -----------------------------------------------------------
    def _build(self) -> None:
        self._build_header()
        theme = self.theme
        body = tk.Frame(self.window, bg=theme.base)
        body.pack(fill="both", expand=True, padx=22, pady=16)
        self._status_label = tk.Label(
            body,
            text="",
            bg=theme.surface,
            fg=theme.foreground,
            font=self._type.font("sm"),
            anchor="w",
            justify="left",
            wraplength=700,
            padx=14,
            pady=12,
        )
        self._status_label.pack(fill="x", pady=(0, 10))
        self._note = tk.Label(
            body,
            text=HONESTY_LINE,
            bg=theme.base,
            fg=theme.text_dim,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=700,
        )
        self._note.pack(fill="x", pady=(0, 10))

        controls = tk.Frame(body, bg=theme.base)
        controls.pack(fill="x", pady=(0, 8))
        self._enabled_check = tk.Checkbutton(
            controls,
            text="Enable the local API",
            variable=self._enabled_var,
            command=self._on_toggle_enabled,
            bg=theme.base,
            fg=theme.foreground,
            activebackground=theme.base,
            activeforeground=theme.foreground,
            selectcolor=theme.surface,
            font=self._type.font("sm"),
            anchor="w",
        )
        self._enabled_check.pack(side="left")

        actions = tk.Frame(body, bg=theme.base)
        actions.pack(fill="x", pady=(4, 0))
        self._provision_button = self._button(actions, "Create token…", self._on_provision)
        self._provision_button.pack(side="left", padx=(0, 6))
        self._start_button = self._button(actions, "Start", self._on_start)
        self._start_button.pack(side="left", padx=(0, 6))
        self._stop_button = self._button(actions, "Stop", self._on_stop)
        self._stop_button.pack(side="left", padx=6)
        self._restart_button = self._button(actions, "Restart", self._on_restart)
        self._restart_button.pack(side="left", padx=6)
        self._refresh_button = self._button(actions, "Refresh", self._refresh)
        self._refresh_button.pack(side="left", padx=6)
        self._rotate_button = self._button(actions, "Rotate token…", self._on_rotate)
        self._rotate_button.pack(side="left", padx=6)

        self._message = tk.Label(
            body,
            text="",
            bg=theme.base,
            fg=theme.text_secondary,
            font=self._type.font("2xs"),
            anchor="w",
            justify="left",
            wraplength=700,
        )
        self._message.pack(fill="x", pady=(10, 0))

    def _build_header(self) -> None:
        header = DialogHeader(
            self.window,
            title=TITLE,
            subtitle=SUBTITLE,
            theme=self.theme,
            icon="🔌",
            eyebrow="SYSTEM",
            accent=False,
            typography=self._type,
            on_close=self._close,
        )
        self._window_controls = header.controls

    def _button(self, parent: tk.Misc, text: str, command: Callable[[], None]) -> tk.Button:
        return button(
            parent,
            text,
            command,
            theme=self.theme,
            typography=self._type,
            variant="secondary",
            small=True,
            anchor="center",
        )

    def _after_build(self) -> None:
        self._refresh()
        self._set_message("")

    # -- state ------------------------------------------------------------
    def _refresh(self) -> None:
        try:
            status = self.service.status()
        except Exception as error:
            self._set_message(self.service.error_text(error), error=True)
            return
        self._enabled_var.set(bool(status.enabled))
        self._status_label.configure(text=status.describe())
        running = bool(status.running)
        enabled = bool(status.enabled)
        token_ready = bool(status.token.present and status.token.valid)
        self._provision_button.configure(
            state="normal" if not self._busy and not token_ready else "disabled"
        )
        self._start_button.configure(
            state="normal" if enabled and token_ready and not running and not self._busy else "disabled"
        )
        self._stop_button.configure(state="normal" if running and not self._busy else "disabled")
        self._restart_button.configure(state="normal" if enabled and token_ready and not self._busy else "disabled")
        self._rotate_button.configure(state="normal" if token_ready and not self._busy else "disabled")
        self._enabled_check.configure(state="normal" if not self._busy else "disabled")

    def _set_message(self, text: str, *, error: bool = False) -> None:
        self._message.configure(
            text=text,
            fg=self.theme.danger if error and hasattr(self.theme, "danger") else self.theme.text_secondary,
        )

    def _on_toggle_enabled(self) -> None:
        if self._busy:
            return
        enabled = bool(self._enabled_var.get())
        try:
            status = self.service.set_enabled(enabled)
        except Exception as error:
            self._set_message(self.service.error_text(error), error=True)
            self._refresh()
            return
        self._refresh()
        self._set_message(
            "The local API is enabled. Press Start to open the loopback service."
            if status.enabled
            else "The local API is disabled; any running service was stopped."
        )

    # -- lifecycle --------------------------------------------------------
    def _on_provision(self) -> None:
        if self._busy:
            return
        if not messagebox.askyesno(
            "Create the local API token?",
            "This creates a new bearer token in its private file. "
            "It is never shown in this window. Continue?",
            parent=self.window,
        ):
            return
        self._run(
            self.service.provision_token,
            "The token was created. Press Start to open the local API.",
        )

    def _on_start(self) -> None:
        self._run(self.service.start, "The local API started.")

    def _on_stop(self) -> None:
        self._run(self.service.stop, "The local API stopped.")

    def _on_restart(self) -> None:
        self._run(self.service.restart, "The local API restarted.")

    def _on_rotate(self) -> None:
        if self._busy:
            return
        if not messagebox.askyesno(
            "Rotate the local API token?",
            "This replaces the bearer token and invalidates the previous one. "
            "A running service is stopped and restarted. Continue?",
            parent=self.window,
        ):
            return
        self._run(
            self.service.rotate_token,
            "The token was rotated. Existing clients must use the new token.",
        )

    def _run(self, action: Callable[[], Any], success: str) -> None:
        if self._busy:
            return
        self._busy = True
        self._set_message("Working…")
        self._refresh_buttons()
        thread = threading.Thread(target=self._work, args=(action, success), daemon=True)
        thread.start()
        self._schedule_pump()

    def _refresh_buttons(self) -> None:
        state = "disabled" if self._busy else "normal"
        for widget in (
            self._start_button,
            self._stop_button,
            self._restart_button,
            self._provision_button,
            self._refresh_button,
            self._rotate_button,
            self._enabled_check,
        ):
            widget.configure({"state": state})

    def _work(self, action: Callable[[], Any], success: str) -> None:
        try:
            action()
        except Exception as error:
            self._results.put((self._done, success, error))
        else:
            self._results.put((self._done, success, None))

    def _schedule_pump(self) -> None:
        if self._closed:
            return
        self._pump_after = self.window.after(80, self._pump)

    def _pump(self) -> None:
        self._pump_after = None
        if self._closed:
            return
        drained = False
        while True:
            try:
                callback, value, error = self._results.get_nowait()
            except queue.Empty:
                break
            drained = True
            callback(value, error)
        if self._busy or drained:
            self._schedule_pump()

    def _done(self, success: str, error: Exception | None) -> None:
        self._busy = False
        self._refresh()
        if error is not None:
            self._set_message(self.service.error_text(error), error=True)
        else:
            self._set_message(success)

    # -- close ------------------------------------------------------------
    def _close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._pump_after is not None:
            try:
                self.window.after_cancel(self._pump_after)
            except tk.TclError:
                pass
            self._pump_after = None
        if self._on_close is not None:
            self._on_close()
        self.window.destroy()


__all__ = ["LocalApiDialog"]
