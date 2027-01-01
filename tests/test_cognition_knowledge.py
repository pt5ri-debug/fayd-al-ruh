"""The cognition knowledge surface: search, relations, causes, and cited answers."""

from __future__ import annotations

import gc
import json
import time
from pathlib import Path

import pytest
from gui.cognition import CognitiveService, ConceptRow, RelationRow


@pytest.fixture()
def service(tmp_path: Path) -> CognitiveService:
    return CognitiveService(data_root=tmp_path)


def test_concept_search_finds_english_and_arabic(service: CognitiveService) -> None:
    rows = service.concepts("porosity")
    assert rows
    assert isinstance(rows[0], ConceptRow)
    assert rows[0].label == "porosity"
    assert rows[0].relation_count > 0
    arabic = service.concepts("المسامية")
    assert arabic
    assert arabic[0].label == "porosity"


def test_a_blank_search_returns_nothing(service: CognitiveService) -> None:
    assert service.concepts("   ") == ()
    assert service.concepts("") == ()


def test_one_concept_carries_its_typed_relations(service: CognitiveService) -> None:
    report = service.concept("porosity")
    assert report.ok is True
    assert "porosity" in report.title
    assert any("increases" in line for line in report.lines)
    assert report.data["concept"]["label"] == "porosity"
    assert report.data["relations"]


def test_an_unknown_concept_is_reported_not_invented(service: CognitiveService) -> None:
    report = service.concept("not-a-real-concept")
    assert report.ok is False
    assert "no concept" in report.title.lower()


def test_relations_have_a_direction_and_a_confidence(service: CognitiveService) -> None:
    rows = service.relations("porosity")
    assert rows
    assert all(isinstance(row, RelationRow) for row in rows)
    assert {row.direction for row in rows} == {"incoming", "outgoing"}
    assert any(row.target == "permeability" and row.direction == "outgoing" for row in rows)
    assert any(row.source == "density_log" and row.direction == "incoming" for row in rows)


def test_a_causal_chain_is_directed_and_real(service: CognitiveService) -> None:
    report = service.causal("waterflood", "production", max_depth=3)
    assert report.ok is True
    assert report.data["hops"] >= 1
    assert report.data["nodes"][0] == "waterflood"
    assert report.data["nodes"][-1] == "production"


def test_no_causal_path_is_an_honest_answer(service: CognitiveService) -> None:
    report = service.causal("porosity", "drilling_fluid")
    assert report.ok is False
    assert "no directed causal chain" in report.title.lower()


def test_a_connection_is_walked_with_its_direction(service: CognitiveService) -> None:
    report = service.connection("porosity", "permeability", max_hops=3)
    assert report.ok is True
    assert report.data["hops"] == 1
    assert report.lines


def test_an_unknown_connection_is_reported(service: CognitiveService) -> None:
    report = service.connection("porosity", "not-a-real-concept")
    assert report.ok is False
    assert "no connection" in report.title.lower()


def test_a_grounded_answer_uses_the_injected_assistant(tmp_path: Path) -> None:
    asked: list[str] = []

    def ask(question: str) -> str:
        asked.append(question)
        return "Porosity is the void fraction.\n\nSources:\n  - [corpus] Reservoir rock"

    service = CognitiveService(data_root=tmp_path, ask=ask)
    report = service.grounded_answer("what is porosity?")
    assert report.ok is True
    assert "Sources:" in report.detail
    assert asked == ["what is porosity?"]


def test_a_grounded_answer_without_an_assistant_is_honest(tmp_path: Path) -> None:
    service = CognitiveService(data_root=tmp_path)
    report = service.grounded_answer("what is porosity?")
    assert report.ok is False
    assert "no grounded assistant" in report.title.lower()


def test_the_cli_commands_drive_the_same_service(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    import cli.cognition as cli

    service = CognitiveService(data_root=tmp_path)
    monkeypatch.setattr(cli, "_controller", lambda: service.controller)
    assert cli.main(["concepts", "porosity", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["label"] == "porosity"
    assert cli.main(["causal", "waterflood", "production", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["data"]["hops"] >= 1
    assert cli.main(["connect", "porosity", "not-a-real-concept", "--json"]) == 4


def _display_available() -> bool:
    try:
        import tkinter as tk

        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


def _wait(root, predicate, *, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        root.update()
        time.sleep(0.01)
    return predicate()


@pytest.mark.skipif(not _display_available(), reason="no display available")
def test_the_window_knowledge_section_searches_and_reads(tmp_path: Path) -> None:
    import tkinter as tk

    from gui.app import DARK_THEME
    from gui.cognition_dialog import CognitionDialog

    service = CognitiveService(data_root=tmp_path)
    root = tk.Tk()
    root.withdraw()
    dialog = CognitionDialog(
        root, service, theme=DARK_THEME, font="TkDefaultFont", mono="TkFixedFont"
    )
    try:
        root.update()
        assert _wait(root, lambda: not dialog._busy)
        dialog._concept_query_var.set("porosity")
        dialog._on_concepts()
        assert _wait(root, lambda: not dialog._busy)
        transcript = "\n".join(card.get("1.0", "end") for card in dialog._cards)
        assert "porosity" in transcript
        assert _wait(root, lambda: not dialog._busy)
        dialog._concept_label_var.set("porosity")
        dialog._on_concept()
        assert _wait(root, lambda: not dialog._busy)
        transcript = "\n".join(card.get("1.0", "end") for card in dialog._cards)
        assert "increases" in transcript
    finally:
        root.destroy()
        gc.collect()


def test_an_incoming_relation_is_drawn_in_the_right_direction() -> None:
    service = CognitiveService(data_root=None)
    rows = service.relations("permeability", limit=100)
    incoming = next(row for row in rows if row.direction == "incoming")
    assert incoming.describe().startswith(f"{incoming.target} ← {incoming.source}")
