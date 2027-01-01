"""The redesigned interface: operating modes, Markdown rendering, and the window.

The headless parts (modes, persistence, Markdown, the service's mode wiring) run
without a display; the window parts are skipped unless a display (or Xvfb) is
available, exactly like ``tests/test_gui.py``.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from core.command_router import NaturalLanguageRouter, RouteKind
from core.jarvis import JarvisMode, JarvisTurn
from core.tools import build_sandbox
from gui import markdown as md
from gui import modes
from gui.modes import HistoryItem
from gui.service import ChatService

from tests.conftest import TK_AVAILABLE


class FakeSession:
    """A minimal stand-in for ``JarvisMode`` with a real sandboxed router."""

    def __init__(self, router: NaturalLanguageRouter | None = None) -> None:
        self.router = router
        self.assistant: Any = SimpleNamespace(name="grounded")
        self.voice = SimpleNamespace(assistant=self.assistant)
        self.help_text = "help"
        self.memory: Any = None
        self._conversation = SimpleNamespace(id="CNV-fake")
        self.saved_ids: tuple[str, ...] = ()
        # A live internet-lookup switch: the window's control reads and flips this.
        self._web_enabled = False

    def web_available(self) -> bool:
        return True

    def web_enabled(self) -> bool:
        return self._web_enabled

    def set_web(self, enabled: bool) -> bool:
        self._web_enabled = bool(enabled)
        return self._web_enabled

    @property
    def conversation(self) -> SimpleNamespace:
        return self._conversation

    def handle(self, message: str, *, require_wake: bool = False, speak: bool = True) -> JarvisTurn:
        return JarvisTurn(heard=message, response="ok", woke=True, routed="answer")

    def reset_conversation(self) -> SimpleNamespace:
        self._conversation = SimpleNamespace(id="CNV-new")
        return self._conversation

    def save_session(self) -> str:
        return f"Saved this conversation as {self.conversation.id}."

    def resume_session(self, conversation_id: str) -> bool:
        self._conversation = SimpleNamespace(id=conversation_id)
        return True

    def list_sessions(self) -> tuple[str, ...]:
        return self.saved_ids


def _service(tmp_path, *, operating_mode: str | None = None, read_write: bool = False) -> ChatService:
    sandbox = build_sandbox(tmp_path, read_only=not read_write)
    session = FakeSession(NaturalLanguageRouter(sandbox))
    return ChatService(
        mode=cast(JarvisMode, session),
        operating_mode=operating_mode,
        data_root=tmp_path,
    )


def _chip(bar: Any, key: str) -> Any:
    """The chip for ``key``, asserted present.

    The row is built from :data:`gui.app.MODEL_BUTTONS`, so a missing chip is a
    test failure; asserting it here keeps the ``None`` out of every call site.
    """
    button = bar.button(key)
    assert button is not None, key
    return button


def _fake_mouth() -> Any:
    """A stand-in mouth that answers, so a switch can be exercised with no model."""
    return SimpleNamespace(
        name="fake",
        ask=lambda _question: SimpleNamespace(
            text="ok", citations=(), used_web=False,
            relation_facts=(), relation_conflicts=(),
        ),
        describe=lambda: "a fake mouth",
    )


def _fake_model_chat_service(mouth: str) -> Any:
    """A stand-in per-model chat service, so its window opens with no session.

    It carries the same small surface the window reads -- name, logo, voice,
    model list, and an ``ask`` -- so the dedicated window can be opened and
    driven in a test without building a real conversation.
    """
    from core.mouth_profile import DEFAULT_NAMES

    name = DEFAULT_NAMES.get(mouth, mouth)
    return SimpleNamespace(
        mouth=mouth,
        name=name,
        session=None,
        blurb=lambda: "a fake model mouth",
        logo_path=lambda: None,
        set_name=lambda value: name,
        set_logo=lambda source: None,
        clear_logo=lambda: None,
        voice_key=lambda: "man-1",
        set_voice=lambda key: key,
        voice_sections=lambda: (),
        voice_label=lambda key: key,
        reading_available=lambda: False,
        read_aloud=lambda text: SimpleNamespace(silent=True),
        save_speech=lambda text, path: path,
        model_choices=lambda: (),
        model_key=lambda: "",
        set_model=lambda key: key,
        model_ready=lambda: False,
        model_status=lambda: "a fake model",
        describe=lambda: "a fake model",
        ask=lambda message: SimpleNamespace(text="ok", hint=""),
        new_conversation=lambda: "CNV-fake",
        save=lambda: "saved",
        microphone_available=lambda: False,
        asr_status=lambda: "no microphone",
        recognizer_name=lambda: "transcript",
        start_recording=lambda: None,
        stop_recording=lambda: None,
        transcribe=lambda recording: "",
        # The lookup switch: only the sources mouth can search, so a model mouth
        # reports it unavailable (the window greys the control).
        web_available=lambda: mouth == "sources",
        web_enabled=lambda: False,
        set_web=lambda enabled: bool(enabled) and mouth == "sources",
        web_status=lambda: "Internet lookups: on or off",
    )


# --- modes ----------------------------------------------------------------


def test_mode_labels_are_exact() -> None:
    # The window has one operating mode: the project's own model.
    assert [mode.label for mode in modes.MODES] == ["Fayd Al-Ruh Model"]
    assert modes.FAYD_MODEL_MODE == "Fayd Al-Ruh Model"
    assert modes.MODES[0].key == "ai"
    assert modes.MODES[0].allows_tools is False


def test_resolve_mode_by_key_label_and_default() -> None:
    assert modes.resolve_mode("ai").key == "ai"
    assert modes.resolve_mode("Fayd Al-Ruh Model").key == "ai"
    # The retired "jarvics" key resolves to the one mode rather than raising.
    assert modes.resolve_mode("jarvics").key == "ai"
    assert modes.resolve_mode(None).key == "ai"
    assert modes.resolve_mode("nonsense").key == "ai"  # never raises


def test_mode_persists_and_reloads(tmp_path) -> None:
    assert modes.load_mode_key(tmp_path) == "ai"
    modes.save_mode_key(tmp_path, "ai")
    assert modes.load_mode_key(tmp_path) == "ai"
    # An unknown value (including the retired "jarvics") falls back to the default.
    modes.save_mode_key(tmp_path, "not-a-mode")
    assert modes.load_mode_key(tmp_path) == "ai"


def test_answer_only_router_never_plans_a_tool(tmp_path) -> None:
    real = NaturalLanguageRouter(build_sandbox(tmp_path, read_only=False))
    answer = modes.AnswerOnlyRouter(real.sandbox)
    # A sentence the real router would run as a tool is answered, not executed.
    assert real.route("list the files in notes/").kind is RouteKind.TOOL
    assert answer.route("list the files in notes/").kind is RouteKind.ANSWER


def test_history_groups_by_date() -> None:
    now = datetime(2026, 10, 11, tzinfo=UTC)
    items = [
        HistoryItem("a", "today", now),
        HistoryItem("b", "yesterday", now - timedelta(days=1)),
        HistoryItem("c", "week", now - timedelta(days=3)),
        HistoryItem("d", "month", now - timedelta(days=20)),
        HistoryItem("e", "old", now - timedelta(days=99)),
        HistoryItem("f", "undated", None),
    ]
    grouped = dict(modes.group_by_date(items, now=now))
    assert [i.session_id for i in grouped["Today"]] == ["a"]
    assert [i.session_id for i in grouped["Yesterday"]] == ["b"]
    assert [i.session_id for i in grouped["Previous 7 days"]] == ["c"]
    assert [i.session_id for i in grouped["Previous 30 days"]] == ["d"]
    assert [i.session_id for i in grouped["Older"]] == ["e", "f"]


def test_search_items_matches_label_and_snippet() -> None:
    items = (
        HistoryItem("a", "Porosity basics", None, snippet="pore space"),
        HistoryItem("b", "Drilling mud", None, snippet="mud weight"),
    )
    assert [i.session_id for i in modes.search_items(items, "porosity")] == ["a"]
    assert [i.session_id for i in modes.search_items(items, "mud weight")] == ["b"]
    assert modes.search_items(items, "") == items


# --- markdown -------------------------------------------------------------


def test_render_markdown_recognises_blocks() -> None:
    text = (
        "# Title\n\nA paragraph.\n\n- one\n- two\n\n1. first\n\n> quote\n\n"
        "```python\nx = 1\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n---\n"
    )
    kinds = [block.kind for block in md.render_markdown(text)]
    assert md.HEADING in kinds
    assert kinds.count(md.BULLET) == 2
    assert md.NUMBER in kinds
    assert md.QUOTE in kinds
    assert md.CODE in kinds
    assert md.TABLE in kinds
    assert md.RULE in kinds


def test_inline_marks_bold_and_code_but_not_multiplication() -> None:
    segments = md.parse_inline("**bold** and `code` and 2 * 3")
    kinds = [(s.kind, s.text) for s in segments]
    assert ("bold", "bold") in kinds
    assert ("code", "code") in kinds
    # The multiplication stays plain text -- no accidental italic.
    assert any(s.kind == "text" and "2 * 3" in s.text for s in segments)


def test_highlight_code_classifies_tokens() -> None:
    spans = md.highlight_code("def f(x):\n    return 'a'  # note 42")
    kinds = {s.kind for s in spans}
    assert "keyword" in kinds
    assert "string" in kinds
    assert "comment" in kinds


def test_iter_styled_lines_round_trips_the_text() -> None:
    text = "# H\n\n- a\n- b\n\n```py\nx = 1\n```\n\nplain 2 * 3"
    styled = md.iter_styled_lines(text)
    assert "\n".join(line.text for line in styled) == text
    assert any(line.kind == md.HEADING for line in styled)
    assert any(line.in_code for line in styled)


# --- service mode wiring --------------------------------------------------


def test_service_defaults_to_the_fayd_model_mode(tmp_path) -> None:
    service = _service(tmp_path)
    assert service.operating_mode.label == "Fayd Al-Ruh Model"
    assert service.tools_enabled is False
    # The one mode answers with the answer-only router, so no tool can be planned.
    assert service.mode.router is service._answer_router
    assert service.mode.router.route("list the files in notes/").kind is RouteKind.ANSWER


def test_service_switching_to_the_one_mode_keeps_the_answer_router(tmp_path) -> None:
    service = _service(tmp_path)
    spec = service.set_operating_mode("ai")
    assert spec.label == "Fayd Al-Ruh Model"
    assert service.tools_enabled is False
    assert service.mode.router is service._answer_router
    assert modes.load_mode_key(tmp_path) == "ai"
    # A tool sentence is answered, never run: the router decides ANSWER.
    assert service.mode.router.route("list the files in notes/").kind is RouteKind.ANSWER


def test_service_reads_a_saved_mode(tmp_path) -> None:
    # The retired "jarvics" key resolves to the one mode on load.
    modes.save_mode_key(tmp_path, "jarvics")
    service = _service(tmp_path)
    assert service.operating_mode_key == "ai"


def test_preview_marks_a_write_as_needing_confirmation(tmp_path) -> None:
    service = _service(tmp_path, read_write=True)
    preview = service.preview_execution("write to file notes/a.txt: permeability is high")
    assert preview.kind == "tool"
    assert preview.needs_confirmation is True
    assert any(step["tool"] == "write_file" for step in preview.steps)
    # A read-only request does not need confirmation.
    read = service.preview_execution("list the files")
    assert read.needs_confirmation is False


def test_service_lists_tool_names(tmp_path) -> None:
    service = _service(tmp_path)
    names = service.tool_names
    assert "calculator" in names
    assert "list_dir" in names


def test_saved_session_summaries_are_newest_first(tmp_path) -> None:
    from core.conversation import ConversationMemory
    from storage.json_store import JsonStore

    memory = ConversationMemory(JsonStore(tmp_path / "jarvis"))
    older = memory.start("older")
    older.add_user("what is porosity?")
    memory.save(older)
    newer = memory.start("newer")
    newer.add_user("what is permeability?")
    newer.created_at = datetime.now(UTC)
    memory.save(newer)

    session = FakeSession()
    session.memory = memory
    session.saved_ids = (older.id, newer.id)
    service = ChatService(mode=cast(JarvisMode, session), data_root=tmp_path)

    items = service.saved_session_summaries()
    assert {item.session_id for item in items} == {older.id, newer.id}
    # The label is the first user turn, so the sidebar shows a readable title.
    assert any("permeability" in item.label for item in items)


# --- window (only when a display is available) ----------------------------


def _display_available() -> bool:
    try:
        import tkinter as tk

        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


def _pillow_available() -> bool:
    try:
        import PIL  # noqa: F401
    except Exception:
        return False
    return True


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_header_model_control_returns_to_the_fayd_model(tmp_path) -> None:
    """The header control names the model, and pressing it answers with it again."""
    import tkinter as tk

    from gui.app import MOUTH_CHOICES, FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        # The control names the project's one model and is a real button.
        assert isinstance(app._mode_menu, tk.Button)
        assert app._mode_var.get() == "Fayd Al-Ruh Model"
        # "From trained model" is gone from the selector, and Jarvis now reads as
        # the internal-sources-plus-web mouth.
        labels = [text for _key, text in MOUTH_CHOICES]
        assert "From trained model" not in labels
        assert "Jarvis (Internal Sources + Web)" in labels
        # Pressing the control asks the one switch to answer with the model again.
        calls: list[str] = []
        app._switch_mouth = calls.append  # type: ignore[assignment]
        app._on_mode_menu()
        assert calls == ["model"]
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_has_one_mode_and_preserves_messages(tmp_path) -> None:
    """The header names the one model (Fayd Al-Ruh Model); messages survive."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        app._add_bubble("assistant", "keep me across the mode switch")
        assert app.service.operating_mode.label == "Fayd Al-Ruh Model"
        assert app._mode_var.get() == "Fayd Al-Ruh Model"
        # The one mode cannot be switched away: setting it again is a no-op and
        # the transcript is untouched.
        app._set_mode(modes.resolve_mode("ai"))
        root.update()
        assert app.service.operating_mode.label == "Fayd Al-Ruh Model"
        texts = [entry.text for entry in app._rows]
        assert any("keep me across the mode switch" in text for text in texts)
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_renders_markdown_tags(tmp_path) -> None:
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        text = "# Heading\n\n- item\n\n**bold** and `code`"
        bubble = app._add_bubble("assistant", text)
        root.update()
        assert bubble.get("1.0", "end-1c") == text  # exact round-trip
        assert bubble.tag_ranges("heading")
        assert bubble.tag_ranges("bullet")
        assert bubble.tag_ranges("bold")
        assert bubble.tag_ranges("inline_code")
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_never_asks_for_tool_confirmation(tmp_path) -> None:
    """The one mode never runs a tool, so a write sentence is answered, not run."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path, read_write=True))
        root.update()
        app._entry.insert("1.0", "write to file notes/a.txt: permeability is high")
        app._on_send()
        root.update()
        # No tool plan is ever proposed, so nothing waits for approval.
        assert app._pending_message is None
        assert app.service.tools_enabled is False
        assert not (tmp_path / "notes" / "a.txt").exists()
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_sidebar_collapses_and_reopens(tmp_path) -> None:
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.geometry("1200x800")
        for _ in range(5):
            root.update()
        assert app._sidebar_visible is True
        app._toggle_sidebar()
        root.update()
        assert app._sidebar_visible is False
        assert not app._sidebar.winfo_ismapped()
        app._toggle_sidebar()
        root.update()
        assert app._sidebar_visible is True
        assert app._sidebar.winfo_ismapped()
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_sidebar_hides_the_mouth_actions(tmp_path) -> None:
    """The four "Answer from ..." rows are hidden; the header selector still switches."""
    import tkinter as tk

    from gui.actions import visible_actions
    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        app._toggle_settings()
        root.update()

        labels = [button.cget("text") for button in app._action_buttons]
        for mouth in ("Ultron", "Vision", "Banner", "Cloud"):
            assert not any(f"Answer from {mouth}" in text for text in labels)
        assert len(app._action_buttons) == len(visible_actions())
        # The header selector remains the live mouth switch.
        assert app._source_var.get() == app.service.source
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_settings_hides_the_answering_mouth_radios(tmp_path) -> None:
    """The sidebar settings no longer list the answering mouths; the header does."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        app._toggle_settings()
        root.update()

        def walk(widget, out):
            for child in widget.winfo_children():
                out.append(child)
                walk(child, out)

        widgets: list = []
        walk(app._settings_panel, widgets)
        # No radio for any mouth remains in the panel, and the header's variable
        # still tracks the live mouth (the header selector is the one switch).
        mouth_keys = {"sources", "model", "ultron", "vision", "banner", "cloud"}
        radios = [w for w in widgets if isinstance(w, tk.Radiobutton)]
        assert not any(w.cget("value") in mouth_keys for w in radios)
        assert app._source_var.get() == app.service.source
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_has_no_tools_section_in_the_sidebar(tmp_path) -> None:
    """The sidebar's **Tools** list is gone; the sandbox itself is unchanged."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        # The panel is not built any more, and the service still knows the tools.
        assert not hasattr(app, "_tools_panel")
        assert app.service.tool_names
        # The one mode never enables a tool, and re-applying it must not raise.
        app._set_mode(modes.resolve_mode("ai"))
        root.update()
        assert app.service.tools_enabled is False
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_image_dialog_puts_the_preview_on_the_right(tmp_path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_gen import ImageGenerationService
    from gui.image_gen_dialog import ImageGenDialog

    root = tk.Tk()
    try:
        service = ImageGenerationService(root=tmp_path)
        dialog = ImageGenDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        root.update()
        # The preview lives in its own column, to the right of the controls.
        assert int(dialog._controls_column.grid_info()["column"]) == 0
        assert int(dialog._side_column.grid_info()["column"]) == 1
        assert dialog._side_column.master is dialog._controls_column.master
    finally:
        root.destroy()



@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_image_dialog_preview_is_a_third_of_the_window(tmp_path) -> None:
    """The preview column is 30% of the window width, before and after a render."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_gen import ImageGenerationService
    from gui.image_gen_dialog import PREVIEW_FRACTION, ImageGenDialog

    root = tk.Tk()
    try:
        root.geometry("1600x1000")
        service = ImageGenerationService(root=tmp_path)
        dialog = ImageGenDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        for _ in range(20):
            root.update()
        window_width = dialog.window.winfo_width()
        assert PREVIEW_FRACTION == 0.30
        # The visible preview box is 30% of the window width, before any render.
        preview_before = dialog._preview.winfo_width()
        assert preview_before > 1
        assert abs(preview_before - int(window_width * PREVIEW_FRACTION)) <= 2

        report = service.generate("a red spiral 512x512")
        assert report.ok
        dialog._show_preview(report.path)
        for _ in range(20):
            root.update()
        # The generated image fits the preview's own width -- unchanged by the
        # render, so the picture is as wide as the box it replaced. With Pillow
        # (the [image]/[ocr] extra) the fit is exact; Tk's integer ``subsample``
        # fallback can only round down, so it is never wider.
        assert dialog._photo is not None
        assert dialog._photo.width() <= preview_before
        assert dialog._preview.winfo_width() == preview_before
        if _pillow_available():
            assert dialog._photo.width() == preview_before

        # Resizing the window re-fits the picture to the new 30% preview box.
        dialog.window.geometry("800x600")
        for _ in range(40):
            root.update()
        resized = dialog.window.winfo_width()
        assert abs(dialog._preview.winfo_width() - int(resized * PREVIEW_FRACTION)) <= 2
        assert dialog._photo.width() <= dialog._preview.winfo_width()
        assert dialog._photo.width() < preview_before
    finally:
        root.destroy()


def _sample_image(tmp_path):
    """A real PNG on disk, written by the project's own generator (no Pillow needed)."""
    from core.imagegen import ImageRequest, ProceduralImageGenerator

    image = ProceduralImageGenerator().generate(
        ImageRequest(prompt="a blue rig", width=512, height=384)
    )
    path = tmp_path / "source.png"
    path.write_bytes(image.png)
    return path


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_edit_dialog_puts_the_preview_on_the_right(tmp_path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_edit import ImageEditService
    from gui.image_edit_dialog import ImageEditDialog

    root = tk.Tk()
    try:
        service = ImageEditService(root=tmp_path)
        dialog = ImageEditDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        root.update()
        assert int(dialog._controls_column.grid_info()["column"]) == 0
        assert int(dialog._side_column.grid_info()["column"]) == 1
        assert dialog._side_column.master is dialog._controls_column.master
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_edit_dialog_preview_is_a_third_of_the_window(tmp_path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_edit import ImageEditService
    from gui.image_edit_dialog import PREVIEW_FRACTION, ImageEditDialog

    root = tk.Tk()
    try:
        root.geometry("1600x1000")
        service = ImageEditService(root=tmp_path)
        dialog = ImageEditDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        for _ in range(20):
            root.update()
        window_width = dialog.window.winfo_width()
        assert PREVIEW_FRACTION == 0.30
        preview_before = dialog._preview.winfo_width()
        assert preview_before > 1
        assert abs(preview_before - int(window_width * PREVIEW_FRACTION)) <= 2

        # Loading a picture scales it to the preview's own width, unchanged by the
        # load -- the picture is as wide as the box it sits in.
        dialog._load_source(str(_sample_image(tmp_path)))
        for _ in range(20):
            root.update()
        assert dialog._photo is not None
        assert dialog._photo.width() <= preview_before
        assert dialog._preview.winfo_width() == preview_before
        if _pillow_available():
            assert dialog._photo.width() == preview_before

        # Resizing the window re-fits the picture to the new 30% preview box.
        dialog.window.geometry("800x600")
        for _ in range(40):
            root.update()
        resized = dialog.window.winfo_width()
        assert abs(dialog._preview.winfo_width() - int(resized * PREVIEW_FRACTION)) <= 2
        assert dialog._photo.width() <= dialog._preview.winfo_width()
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_edit_dialog_applies_an_instruction_and_undoes_it(tmp_path) -> None:
    import time
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_edit import ImageEditService
    from gui.image_edit_dialog import ImageEditDialog

    root = tk.Tk()
    try:
        service = ImageEditService(root=tmp_path)
        dialog = ImageEditDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        dialog._load_source(str(_sample_image(tmp_path)))
        root.update()
        assert dialog._apply_button.cget("state") == "normal"
        assert dialog._undo_button.cget("state") == "disabled"

        dialog._instruction.delete("1.0", "end")
        dialog._instruction.insert("1.0", "rotate 90 and grayscale")
        dialog._on_apply()
        for _ in range(200):
            root.update()
            time.sleep(0.01)
        assert "Saved to" in dialog._status.cget("text")
        assert "rotate 90°" in dialog._status.cget("text")
        assert dialog._undo_button.cget("state") == "normal"
        assert dialog._photo is not None
        assert (dialog._session.raster.width, dialog._session.raster.height) == (384, 512)

        dialog._on_undo()
        root.update()
        assert "Undid" in dialog._status.cget("text")
        assert dialog._undo_button.cget("state") == "disabled"
        assert (dialog._session.raster.width, dialog._session.raster.height) == (512, 384)
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_edit_dialog_reports_an_unrecognised_instruction(tmp_path) -> None:
    import time
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_edit import ImageEditService
    from gui.image_edit_dialog import ImageEditDialog

    root = tk.Tk()
    try:
        service = ImageEditService(root=tmp_path)
        dialog = ImageEditDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        dialog._load_source(str(_sample_image(tmp_path)))
        root.update()
        dialog._instruction.delete("1.0", "end")
        dialog._instruction.insert("1.0", "paint the sky purple")
        dialog._on_apply()
        for _ in range(200):
            root.update()
            time.sleep(0.01)
        # The failure is shown in the danger colour, and the image is unchanged.
        assert "could not find an edit" in dialog._status.cget("text")
        assert dialog._status.cget("fg") == DARK_THEME.danger
        assert dialog._undo_button.cget("state") == "disabled"
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_edit_dialog_offers_the_learned_backend(tmp_path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_edit import ImageEditService
    from gui.image_edit_dialog import ImageEditDialog

    root = tk.Tk()
    try:
        service = ImageEditService(root=tmp_path)
        dialog = ImageEditDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        root.update()
        # Deterministic is the default, so the download button is hidden.
        assert dialog._backend_var.get() == "deterministic"
        assert not dialog._download_button.winfo_ismapped()
        # Switching to the learned backend reveals the download button and names
        # the model honestly.
        dialog._backend_var.set("learned")
        dialog._on_backend_change()
        root.update()
        assert dialog._download_button.winfo_ismapped()
        note = dialog._backend_note.cget("text")
        assert "instruct-pix2pix" in note
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_edit_dialog_learned_backend_without_the_model_reports_honestly(tmp_path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.image_edit import ImageEditService
    from gui.image_edit_dialog import ImageEditDialog

    root = tk.Tk()
    try:
        # The service's root is the tmp dir, so the cached weights are not found:
        # applying a learned edit must say so instead of running a CPU edit.
        service = ImageEditService(root=tmp_path)
        dialog = ImageEditDialog(
            root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
        )
        dialog._load_source(str(_sample_image(tmp_path)))
        dialog._backend_var.set("learned")
        dialog._on_backend_change()
        dialog._instruction.delete("1.0", "end")
        dialog._instruction.insert("1.0", "make the person smile")
        dialog._on_apply()
        root.update()
        assert "not ready" in dialog._status.cget("text")
        assert dialog._status.cget("fg") == DARK_THEME.danger
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_attach_menu_offers_image_editing(tmp_path) -> None:
    """The ＋ menu has a labelled entry that opens the edit window."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        # The ＋ menu names the entry, next to the generate one.
        menu = app._build_attach_menu()
        end = menu.index("end")
        assert end is not None
        labels = [
            menu.entrycget(index, "label")
            for index in range(end + 1)
            if menu.type(index) == "command"
        ]
        assert "Generate an image from text…" in labels
        assert "Edit an image from text…" in labels
        # The opener builds the window without raising.
        app._open_image_edit()
        root.update()
        assert app._image_edit_dialog is not None
        assert app._image_edit_dialog.window.title() == "Edit an image from text"
        app._image_edit_dialog._close()
        root.update()
        assert app._image_edit_dialog is None
    finally:
        root.destroy()


# --- the shared chat composer (only when a display is available) -----------


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_placeholder_is_not_the_user_text() -> None:
    """The hint is an overlay label, so the input holds only the user's words."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="What do you want to build?", on_submit=lambda: None,
        )
        composer.wrap.pack(fill="x")
        root.update()
        assert composer.text() == ""
        assert composer.placeholder_label.winfo_ismapped()
        composer.set_text("hello")
        root.update()
        assert composer.text() == "hello"
        assert not composer.placeholder_label.winfo_ismapped()
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_disables_send_for_whitespace_only() -> None:
    """Send is refused for an empty or whitespace-only message."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None,
        )
        root.update()
        assert composer._submit_enabled and not composer.text().strip()
        # The disc is greyed while there is nothing to send.
        assert composer.send_button.itemcget(composer.send_button._shape, "fill") == DARK_THEME.disabled
        composer.set_text("   ")
        root.update()
        assert composer.send_button.itemcget(composer.send_button._shape, "fill") == DARK_THEME.disabled
        composer.set_text("a real question")
        root.update()
        assert composer.send_button.itemcget(composer.send_button._shape, "fill") == DARK_THEME.primary
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_enter_submits_and_shift_enter_does_not() -> None:
    """Enter sends; Shift+Enter keeps the newline the Text widget inserts."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        calls: list[int] = []
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: calls.append(1),
        )
        composer.wrap.pack(fill="x")
        root.update()
        composer.entry.focus_force()
        root.update()
        composer.entry.event_generate("<Return>")
        root.update()
        assert calls == [1]
        # Shift+Enter inserts a newline and never submits.
        composer.entry.event_generate("<Shift-Return>")
        root.update()
        assert calls == [1]
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_grows_then_caps_within_its_limits() -> None:
    """The input grows with the message and then stops at its maximum height."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None, min_lines=1, max_lines=3,
        )
        composer.wrap.pack(fill="x")
        root.update()
        assert int(composer.entry.cget("height")) == 1
        composer.set_text("one\ntwo\nthree\nfour\nfive")
        root.update()
        assert int(composer.entry.cget("height")) == 3
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_mirrors_a_callers_string_variable() -> None:
    """A screen that drives its panel through a StringVar keeps it in step."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        var = tk.StringVar(value="")
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None, variable=var,
        )
        root.update()
        composer.set_text("typed here")
        root.update()
        assert var.get() == "typed here"
        var.set("set outside")
        root.update()
        assert composer.text() == "set outside"
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_has_no_attach_button_when_not_supported() -> None:
    """A screen with no attachments gets no ＋ button that would lie."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        without = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None, with_attach=False,
        )
        without.wrap.pack(fill="x")
        root.update()
        assert without.attach_button is None
        with_attach = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None,
        )
        with_attach.wrap.pack(fill="x")
        root.update()
        assert with_attach.attach_button is not None
        assert with_attach.attach_button.winfo_ismapped()
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_model_bar_is_opt_in_and_clickable() -> None:
    """The model row exists only when asked for, and each chip forwards its click."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        plain = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None,
        )
        plain.wrap.pack(fill="x")
        root.update()
        with pytest.raises(RuntimeError):
            plain.model_bar()

        calls: list[str] = []
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None, with_model_bar=True,
        )
        composer.wrap.pack(fill="x")
        bar = composer.model_bar()
        bar.add("a", name="Alpha", hint="First", command=lambda: calls.append("a"))
        bar.add("b", name="Beta", hint="Second", command=lambda: calls.append("b"))
        root.update()
        assert bar.keys() == ("a", "b")
        assert bar.button("missing") is None
        _chip(bar, "b").canvas.event_generate("<Button-1>")
        root.update()
        assert calls == ["b"]
        # Only one chip is accented at a time, and the state is readable back.
        bar.set_active("a")
        assert _chip(bar, "a")._active and not _chip(bar, "b")._active
        bar.set_active("b")
        assert _chip(bar, "b")._active and not _chip(bar, "a")._active
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_model_chip_releases_its_command_on_destroy() -> None:
    """A destroyed chip drops the caller's command, so a dead window is not kept alive.

    A Tk widget holds its ``command`` callable for as long as it lives; a bound
    method of the window would put the window in a cycle only the cyclic collector
    could break -- and that can run on a worker thread, where a Tcl call deadlocks.
    """
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None, with_model_bar=True,
        )
        composer.wrap.pack(fill="x")
        bar = composer.model_bar()
        button = bar.add("a", name="Alpha", hint="First", command=lambda: None)
        root.update()
        assert button._command is not None
        button.canvas.destroy()
        root.update()
        assert button._command is None
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_main_window_composer_carries_both_mode_selectors(tmp_path) -> None:
    """The bottom-left toolbar has the Code Studio and Chat Studio pills."""
    import tkinter as tk

    from gui.app import MOUTH_CHOICES, MOUTH_LABELS, FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        code = app._code_mode_selector
        chat = app._chat_mode_selector
        assert code.winfo_ismapped() and chat.winfo_ismapped()
        assert "Code Studio" in code.cget("text")
        # The Chat pill shows the answering mouth in force. The window opens on
        # the project's own model (the Fayd Al-Ruh Model) whenever its checkpoint
        # loads; with a lightweight test session it stays on the grounded mouth,
        # so the assertion is against the live source, not a hard-coded label.
        assert MOUTH_LABELS[app.service.source] in chat.cget("text")

        # The Chat pill lists the same answering models the header selector does,
        # and choosing one switches the mouth.
        chat_menu = chat.nametowidget(chat.cget("menu"))
        labels = [
            chat_menu.entrycget(index, "label")
            for index in range(chat_menu.index("end") + 1)
        ]
        assert labels == [text for _key, text in MOUTH_CHOICES]
        chat_menu.invoke(0)
        root.update()
        assert app.service.source == MOUTH_CHOICES[0][0]
        assert labels[0] in chat.cget("text")

        # The Code Studio pill opens the one real code surface.
        code_menu = code.nametowidget(code.cget("menu"))
        assert code_menu.type(0) == "command"
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_main_window_composer_has_attach_dot_mic_and_send(tmp_path) -> None:
    """The composer carries the ＋, the status dot, the microphone, and Send."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        composer = app._composer
        assert composer.attach_button is not None and composer.attach_button.winfo_ismapped()
        assert composer.status_dot is not None and composer.status_dot.winfo_ismapped()
        assert composer.mic_button is not None and composer.mic_button.winfo_ismapped()
        assert composer.send_button.winfo_ismapped()
        # The toolbars sit below the input, and Send is rightmost.
        assert composer.send_button.winfo_rootx() > composer.mic_button.winfo_rootx()
        assert composer.send_button.winfo_rooty() > composer.entry.winfo_rooty()
    finally:
        root.destroy()


# --- the internet-lookup switch ---------------------------------------------


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_web_toggle_is_opt_in_and_flips() -> None:
    """The composer's Web switch reflects state and calls back with the request."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    requests: list[bool] = []
    root = tk.Tk()
    try:
        root.geometry("900x400")
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask…", on_submit=lambda: None, with_attach=False,
        )
        composer.wrap.pack(fill="x")
        # A screen that never calls add_web_toggle shows no switch at all.
        assert composer.web_toggle is None
        toggle = composer.add_web_toggle(requests.append, initial=False, available=True)
        root.update()
        assert toggle.winfo_ismapped()
        # Off at first: a click asks to turn it on.
        toggle._on_click()
        assert requests == [True]
        # The switch only shows what it is told, so a refused lookup cannot lie.
        assert toggle._on is False
        toggle.set_state(True)
        assert toggle._on is True
        # A click while on asks to turn it off.
        toggle._on_click()
        assert requests == [True, False]
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_web_toggle_is_greyed_when_unavailable() -> None:
    """An unavailable lookup cannot be switched on from the control."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    requests: list[bool] = []
    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask…", on_submit=lambda: None, with_attach=False,
        )
        composer.wrap.pack(fill="x")
        toggle = composer.add_web_toggle(requests.append, initial=False, available=False)
        root.update()
        toggle._on_click()
        assert requests == []  # a dead control calls nothing
        # Live again once the session can search: off, so a click asks for on.
        toggle.set_state(False, available=True)
        toggle._on_click()
        assert requests == [True]
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_web_toggle_releases_its_command_on_destroy() -> None:
    """A destroyed switch drops the caller's bound method (no cycle)."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask…", on_submit=lambda: None, with_attach=False,
        )
        composer.wrap.pack(fill="x")
        toggle = composer.add_web_toggle(lambda _on: None, initial=False, available=True)
        root.update()
        toggle.destroy()
        assert toggle._command is None
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_main_window_composer_carries_the_web_toggle(tmp_path) -> None:
    """The main window's composer shows the switch, off by default, beside the mic."""
    import tkinter as tk

    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        toggle = app._composer.web_toggle
        assert toggle is not None and toggle.winfo_ismapped()
        # Off by default, and the label reads as part of the composer row.
        assert toggle._on is False
        mic = app._composer.mic_button
        assert mic is not None
        assert toggle.winfo_rootx() > mic.winfo_rootx()
        assert toggle.winfo_rooty() > app._composer.entry.winfo_rooty()
    finally:
        root.destroy()


# --- every window's title bar ------------------------------------------------


def test_every_dialog_builds_its_title_bar_from_the_shared_header() -> None:
    """No dialog draws its own title band: all go through the shared components.

    Phase 4 replaced thirteen ``_build_header`` copies and five hand-built "hero"
    bands with :class:`gui.components.DialogHeader` / :class:`HeroHeader`. This
    scans every dialog module's source so a new window cannot quietly reintroduce
    the duplication: it must build its band through one of the shared headers, and
    must not paint the ``titlebar`` band itself.
    """
    import ast
    import pathlib

    gui = pathlib.Path(__file__).resolve().parents[1] / "gui"
    offenders: list[str] = []
    for path in sorted(gui.glob("*_dialog.py")):
        source = path.read_text(encoding="utf-8")
        if "titlebar_edge" not in source and "DialogHeader" not in source \
                and "HeroHeader" not in source:
            continue  # not a window with a title band
        if "DialogHeader" not in source and "HeroHeader" not in source:
            offenders.append(path.name)
            continue
        # It must not *build the band frame itself* -- no ``tk.Frame(<window>,
        # bg=...titlebar)`` (the shared headers own that). A widget drawn *into*
        # the band through the ``extra`` slot may still carry the band colour.
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not (isinstance(func, ast.Attribute) and func.attr == "Frame"):
                continue
            parent_is_window = bool(node.args) and (
                (isinstance(node.args[0], ast.Attribute) and node.args[0].attr == "window")
                or (isinstance(node.args[0], ast.Name) and node.args[0].id == "window")
            )
            if not parent_is_window:
                continue
            for keyword in node.keywords:
                if keyword.arg == "bg" and isinstance(keyword.value, ast.Attribute) \
                        and keyword.value.attr == "titlebar":
                    offenders.append(f"{path.name}:{node.lineno}")
    assert offenders == [], f"dialogs still painting their own title band: {offenders}"


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_every_window_title_bar_has_the_three_controls(tmp_path) -> None:
    """Minimize, maximize, and close live on the main window and every dialog.

    One shared trio, built by ``install_window_controls``, is what makes "every
    window" true rather than aspirational: the main window is checked here, and
    each dialog is checked where it is exercised, so a window that forgot the
    controls fails rather than quietly differing from the rest.
    """
    import tkinter as tk

    from gui.app import FaydGUI
    from gui.window_controls import _CLOSE_GLYPH, _MAXIMIZE_GLYPH, _MINIMIZE_GLYPH

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        controls = app._window_controls
        assert controls.frame.winfo_ismapped()
        glyphs = [
            child.cget("text") for child in controls.frame.winfo_children()
        ]
        assert glyphs == [_MINIMIZE_GLYPH, _MAXIMIZE_GLYPH, _CLOSE_GLYPH]
        # The close control is the window's own close path, not a second one.
        assert controls.close_button is not None
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_title_bars_use_the_dark_grey_band(tmp_path) -> None:
    """The title bar is the dark grey token in both appearances."""
    import tkinter as tk

    from gui.app import DARK_THEME, LIGHT_THEME, FaydGUI

    # A dark grey band, clearly darker than the raised surfaces it sits among,
    # and not the page base it used to be.
    assert DARK_THEME.titlebar != DARK_THEME.base
    assert DARK_THEME.titlebar != LIGHT_THEME.titlebar

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path), theme="dark")
        root.update()
        bar = app._window_controls.frame.master
        assert bar.cget("bg") == DARK_THEME.titlebar
        app._toggle_theme()
        root.update()
        assert app._window_controls.frame.master.cget("bg") == LIGHT_THEME.titlebar
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_a_destroyed_window_releases_its_title_bar_handlers() -> None:
    """A closed window must not be kept alive by its title-bar controls.

    Each button's ``command`` holds a bound method on the controller, which holds
    the window, which owns the buttons -- a cycle a destroyed window only leaves
    when the cyclic collector happens to run, and on a worker thread the Tcl call
    that follows deadlocks (which is how a deck export used to hang). The
    controls drop the handler and clear both commands with the window, so the
    chain is broken the moment the window dies rather than whenever a collection
    happens to run.
    """
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.typography import for_root
    from gui.window_controls import install_window_controls

    root = tk.Tk()
    try:
        root.withdraw()
        window = tk.Toplevel(root)
        header = tk.Frame(window)
        header.pack(fill="x")
        closed: list[int] = []
        controls = install_window_controls(
            window, header, theme=DARK_THEME, typography=for_root(root),
            on_close=lambda: closed.append(1),
        )
        root.update()
        assert controls._close is not None

        window.destroy()
        root.update()

        # The caller's handler is dropped and no button still calls back into it.
        assert controls._close is None
        # The buttons themselves are gone, and the caller's handler was never
        # called again, so a stray event cannot reach the closed window.
        assert not controls.maximize_button.winfo_exists()
        assert closed == []
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_toolbar_controls_have_a_subtle_hover() -> None:
    """The ＋, the mode pills, and Send tint on hover, then restore their rest colour.

    Tk's ``activebackground`` only paints while the button is held, so the
    reference design's hover needs a real ``<Enter>``/``<Leave>`` treatment; the
    control must return to exactly its resting colour on leave.
    """
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None,
        )
        composer.wrap.pack(fill="x")
        selector = composer.add_mode_selector(
            icon="⌘", label="Code Studio", options=[("Open", lambda: None)],
        )
        root.update()

        attach = composer.attach_button
        assert attach is not None
        for widget, rest in (
            (attach, DARK_THEME.surface),
            (selector, DARK_THEME.surface),
        ):
            assert str(widget.cget("bg")) == rest
            widget.event_generate("<Enter>")
            root.update()
            assert str(widget.cget("bg")) == DARK_THEME.surface_raised
            widget.event_generate("<Leave>")
            root.update()
            assert str(widget.cget("bg")) == rest

        # The send disc is a canvas, so its hover is the oval's fill, not a ``bg``.
        # Type a message first: an empty box greys Send out, and a disabled disc
        # deliberately does not lighten (see the next test).
        composer.set_text("hello")
        root.update()
        send = composer.send_button
        rest_fill = str(send.itemcget(send._shape, "fill"))
        send.event_generate("<Enter>")
        root.update()
        hovered = str(send.itemcget(send._shape, "fill"))
        assert hovered != rest_fill
        send.event_generate("<Leave>")
        root.update()
        assert str(send.itemcget(send._shape, "fill")) == rest_fill
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_shared_composer_disabled_send_does_not_lighten_on_hover() -> None:
    """A disabled Send disc keeps its disabled fill when the pointer passes over it."""
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.chat_composer import ChatComposer
    from gui.typography import resolve

    root = tk.Tk()
    try:
        composer = ChatComposer(
            root, theme=DARK_THEME, typography=resolve(root),
            placeholder="Ask", on_submit=lambda: None,
        )
        composer.wrap.pack(fill="x")
        root.update()
        # An empty box already greys Send out.
        disabled_fill = str(composer.send_button.itemcget(composer.send_button._shape, "fill"))
        composer.send_button.event_generate("<Enter>")
        root.update()
        assert str(composer.send_button.itemcget(composer.send_button._shape, "fill")) == disabled_fill
    finally:
        root.destroy()


@pytest.mark.skipif(not TK_AVAILABLE, reason="Tk is unavailable")
def test_composer_hover_blend_derives_from_the_theme_colour() -> None:
    """``_blend`` mixes toward the other colour and passes odd input through."""
    from gui.chat_composer import _blend

    assert _blend("#000000", "#FFFFFF", 0.5) == "#808080"
    assert _blend("#C9B974", "#FFFFFF", 0.0) == "#C9B974"
    # A non-#rrggbb colour (a name, or #rgb) is returned untouched, never mangled.
    assert _blend("gold", "#FFFFFF", 0.2) == "gold"
    assert _blend("#abc", "#FFFFFF", 0.2) == "#abc"


# --- the composer's model-switch row --------------------------------------


@pytest.mark.skipif(not TK_AVAILABLE, reason="Tk is unavailable")
def test_model_button_catalog_is_the_requested_order() -> None:
    """The row names the seven mouths in the order asked for, left to right."""
    from gui.app import MODEL_BUTTONS

    assert MODEL_BUTTONS == (
        ("sources", "Jarvis", "Sources"),
        ("ultron", "Ultron", "General"),
        ("vision", "Vision", "Petroleum"),
        ("banner", "Banner", "Instructor"),
        ("natasha", "Natasha", "Personality"),
        ("hakeem", "Hakeem", "Religion"),
        ("cloud", "Cloud", "Network"),
    )
    # Every chip is a mouth the header selector also offers, so the two controls
    # can never name different models.
    from gui.app import MOUTH_LABELS

    for key, _name, _hint in MODEL_BUTTONS:
        assert key in MOUTH_LABELS, key


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_composer_carries_the_model_row(tmp_path) -> None:
    """The card's bottom row holds one chip per mouth, inside the composer card."""
    import tkinter as tk

    from gui.app import MODEL_BUTTONS, VOICE_ENGINE_BUTTONS, FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.geometry("1180x780")
        for _ in range(8):
            root.update()
        bar = app._model_bar
        # The leading group is the mouths; the trailing group is the speech engines.
        assert bar.model_keys() == tuple(key for key, _n, _h in MODEL_BUTTONS)
        assert bar.engine_keys() == tuple(
            reversed([key for key, _n, _h in VOICE_ENGINE_BUTTONS])
        )
        # Every chip sits *below* the rounded composer card, outside it, so the
        # input panel itself stays uncluttered.
        toolbar_y = app._composer.left_tools.winfo_rooty()
        for key, name, hint in (*MODEL_BUTTONS, *VOICE_ENGINE_BUTTONS):
            button = _chip(bar, key)
            assert button.canvas.winfo_toplevel() is root
            assert button.canvas.winfo_ismapped()
            assert button.name == name and button.hint == hint
            y = button.canvas.winfo_rooty()
            assert y >= toolbar_y, key
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_model_row_accents_the_answering_mouth(tmp_path) -> None:
    """The live mouth's chip is accented; the others are not."""
    import tkinter as tk

    from ai.chat import MOUTH_ULTRON
    from gui.app import MOUTH_LABELS, FaydGUI

    root = tk.Tk()
    try:
        service = _service(tmp_path)
        service.switcher._ultron_loader = lambda: _fake_mouth()
        app = FaydGUI(root, service=service)
        root.update()
        bar = app._model_bar
        # The row accents whichever of its mouths is answering. The window's
        # default is the project's own model, which has no chip (it is the header's
        # model control), so select the sources mouth first and check the accent.
        app._on_source_menu(MOUTH_LABELS["sources"])
        root.update()
        assert _chip(bar, "sources")._active
        assert not _chip(bar, "ultron")._active

        app._on_source_menu(MOUTH_LABELS[MOUTH_ULTRON])
        root.update()
        assert _chip(bar, "ultron")._active
        assert not _chip(bar, "sources")._active

        app._on_source_menu(MOUTH_LABELS["sources"])
        root.update()
        assert _chip(bar, "sources")._active
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_model_row_click_opens_that_models_own_chat(tmp_path) -> None:
    """Clicking a chip opens the dedicated window for that model."""
    import tkinter as tk

    from ai.chat import MOUTH_ULTRON
    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        app.model_chat_service_factory = lambda mouth: _fake_model_chat_service(mouth)
        root.update()
        app._add_bubble("assistant", "keep me in the main transcript")
        before = app.service.source

        _chip(app._model_bar, MOUTH_ULTRON).canvas.event_generate("<Button-1>")
        root.update()
        # A dedicated window for that model is open, in the same appearance.
        dialog = app._model_chat_dialogs[MOUTH_ULTRON]
        assert dialog.window.winfo_toplevel() is not root
        assert dialog.service.mouth == MOUTH_ULTRON
        # The main conversation is untouched: its mouth did not change and its
        # transcript is intact.
        assert app.service.source == before
        assert any("keep me in the main transcript" in row.text for row in app._rows)
        # Clicking the same chip again raises the window rather than opening a
        # second one for the same model.
        _chip(app._model_bar, MOUTH_ULTRON).canvas.event_generate("<Button-1>")
        root.update()
        assert app._model_chat_dialogs[MOUTH_ULTRON] is dialog
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_model_row_chip_opens_a_window_even_when_its_model_is_absent(tmp_path) -> None:
    """A chip still opens its own window when the model is not installed.

    The dedicated window is where the user chooses and downloads a model, so it
    must open even when nothing is present yet -- it reports the real next step
    instead of refusing to appear.
    """
    import tkinter as tk

    from ai.chat import MOUTH_BANNER
    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        app.model_chat_service_factory = lambda mouth: _fake_model_chat_service(mouth)
        root.update()
        before = app.service.source

        _chip(app._model_bar, MOUTH_BANNER).canvas.event_generate("<Button-1>")
        root.update()
        assert MOUTH_BANNER in app._model_chat_dialogs
        # The main conversation's mouth never changed: a chip click opens a window
        # rather than switching the conversation here.
        assert app.service.source == before
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_model_row_wraps_so_no_model_is_cut_off(tmp_path) -> None:
    """A narrow window wraps the row instead of clipping a model out of reach."""
    import tkinter as tk

    from gui.app import MODEL_BUTTONS, VOICE_ENGINE_BUTTONS, FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        bar = app._model_bar
        chips_spec = (*MODEL_BUTTONS, *VOICE_ENGINE_BUTTONS)
        for width in (1180, 900, 700, 520, 420):
            root.geometry(f"{width}x760")
            for _ in range(8):
                root.update()
            chips = [_chip(bar, key) for key, _n, _h in chips_spec]
            right_edge = max(
                chip.canvas.winfo_rootx() + chip.canvas.winfo_width() for chip in chips
            )
            assert right_edge <= bar.frame.winfo_rootx() + bar.frame.winfo_width() + 1, width
            # Every chip is still mapped, so none was dropped to make it fit.
            for key, chip in zip(
                (key for key, _n, _h in chips_spec), chips, strict=True
            ):
                assert chip.canvas.winfo_ismapped(), (width, key)
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_sidebar_has_the_learn_from_a_teacher_entry(tmp_path) -> None:
    """The sidebar carries the endless learner-asks-teacher toggle."""
    import tkinter as tk

    from gui.actions import action_by_key
    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        action = action_by_key("ask-teacher")
        assert action is not None and action.hidden is False
        # The window holds the button, so it can mark the running state.
        assert app._ask_teacher_button is not None
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_ask_teacher_toggles_the_loop_and_streams_turns(tmp_path) -> None:
    """A press starts the loop, a second press stops it, and turns reach the chat."""
    import threading
    import tkinter as tk

    from cognition.asking import AskingTurn
    from gui.app import FaydGUI

    class _Loop:
        """A stand-in loop: it emits one turn and waits to be stopped."""

        def __init__(self, on_turn) -> None:
            self._on_turn = on_turn
            self.stopped = False
            self._done = threading.Event()

        def run(self, *, count=None) -> None:
            self._on_turn(
                AskingTurn(
                    index=1,
                    question="What is porosity?",
                    answer="porosity increases permeability.",
                    teacher_name="linked-teacher",
                    qualified=True,
                    reason="verified",
                )
            )
            # A real loop runs until stopped; block (without touching Tk, which is
            # not thread-safe) so the second press is what ends it.
            self._done.wait(timeout=5.0)

        def stop(self) -> None:
            self.stopped = True
            self._done.set()

    root = tk.Tk()
    try:
        service = _service(tmp_path)
        built: list[_Loop] = []

        def _build_asking_loop(*, on_turn=None, count=None):
            loop = _Loop(on_turn)
            built.append(loop)
            return loop

        service.asking_loop_available = lambda: True  # type: ignore[method-assign]
        service.asking_teacher_name = lambda: "linked-teacher"  # type: ignore[method-assign]
        service.build_asking_loop = _build_asking_loop  # type: ignore[method-assign]
        app = FaydGUI(root, service=service)
        root.update()
        before = len(app._rows)

        app._toggle_asking()
        assert app._asking_active is True
        assert built and app._asking_loop is built[0]
        # The worker thread emits the turn through the queue; drain it as the
        # window's pump would (calling the drain directly keeps the test prompt).
        deadline = time.monotonic() + 5.0
        while len(app._rows) < before + 2 and time.monotonic() < deadline:
            root.update()
            app._drain_asking()
            time.sleep(0.01)
        # The question and the teacher's answer are two new chat rows.
        assert len(app._rows) >= before + 2
        bodies = [entry.body for entry in app._rows]
        assert any("What is porosity?" in body for body in bodies)
        assert any("porosity increases permeability." in body for body in bodies)

        app._toggle_asking()
        assert app._asking_active is False
        assert built[0].stopped is True
    finally:
        root.destroy()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_window_remembers_its_size(tmp_path) -> None:
    """The main window's size is saved on close and restored on the next launch."""
    import tkinter as tk

    from gui.app import FaydGUI, load_window_geometry

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.geometry("900x640")
        root.update()
        app._on_close()
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass
    width, height, _zoomed = load_window_geometry(tmp_path)
    assert (width, height) == (900, 640)


@pytest.mark.skipif(not TK_AVAILABLE, reason="Tk is unavailable")
def test_saved_geometry_rejects_an_unusable_size(tmp_path) -> None:
    """A saved size below the usable minimum falls back to the default opening size."""
    from gui.app import _DEFAULT_WINDOW_SIZE, load_window_geometry

    assert load_window_geometry(tmp_path)[:2] == _DEFAULT_WINDOW_SIZE
    from storage.json_store import JsonStore

    JsonStore(tmp_path).save("gui", "window_geometry", {"width": 100, "height": 100})
    assert load_window_geometry(tmp_path)[:2] == _DEFAULT_WINDOW_SIZE


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_reading_direction_moves_the_navigation(tmp_path) -> None:
    """Choosing RTL packs the navigation on the right; the choice is remembered."""
    import tkinter as tk

    from gui import layout_direction
    from gui.app import FaydGUI

    root = tk.Tk()
    try:
        app = FaydGUI(root, service=_service(tmp_path))
        root.update()
        assert app._nav_side() == "left"
        assert app._sidebar.pack_info()["side"] == "left"
        assert app._direction_alignment() == "left"
        app._toggle_direction()
        root.update()
        assert app._direction == "rtl"
        assert app._nav_side() == "right"
        # The sidebar really moved: it is packed on the right in the rebuilt window.
        assert app._sidebar.pack_info()["side"] == "right"
        # And the direction supplies the default paragraph alignment, so plain
        # text follows it (an explicit Fonts & paragraphs choice would still win).
        assert app._direction_alignment() == "right"
        assert app._chat_type.justify() == "right"
        assert layout_direction.load_direction(tmp_path) == "rtl"
    finally:
        root.destroy()


def test_chat_service_uses_a_character_owner_key_in_the_conversation(tmp_path) -> None:
    """The Characters window's owner key really selects the chat mouth."""
    service = _service(tmp_path)
    identity = service.use_character("jarvis")
    assert identity.owner == "jarvis"
    assert identity.mouth == "sources"
    assert service.source == "sources"
    assert service.mode.context_service.actor == "jarvis"


def test_chat_reply_carries_the_memory_and_learning_context(tmp_path) -> None:
    """The window can show that a turn really used authorized context."""
    from gui.service import ChatReply

    reply = ChatReply(
        text="answer",
        memory_context=("one recalled memory",),
        learning_context=("one learned procedure",),
        context_status="conversation context for fayd_al_ruh: memory 1 item(s); learning 1 item(s)",
    )
    assert reply.context_note() == "Context used: 1 memory item(s), 1 learned item(s)."
    assert ChatReply(text="plain").context_note() == ""


def test_chat_service_keeps_its_studios_under_its_own_data_root(tmp_path) -> None:
    """A service built on a test folder never writes a Studio into the real data/."""
    service = _service(tmp_path)
    assert service.presentation.output_dir == tmp_path / "presentations"
    assert service._importer.store_dir == tmp_path / "knowledge_base"
