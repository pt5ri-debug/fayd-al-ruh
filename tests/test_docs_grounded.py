"""Doc's Studio grounded answers and summaries (real service, fake engines)."""

from __future__ import annotations

from pathlib import Path

from gui.docs_studio import (
    GROUNDED_HEADER,
    SUMMARY_HEADER,
    DocsStudioService,
)

from tests.test_docs_studio import RecordingRunner, write


def test_the_grounded_path_answers_with_the_callers_assistant(tmp_path: Path) -> None:
    asked: list[str] = []

    def ask(question: str) -> str:
        asked.append(question)
        return "Porosity is the void fraction.\n\nSources:\n  - [corpus] Reservoir rock"

    service = DocsStudioService(runner=RecordingRunner(), model_root=tmp_path)
    service.set_ask(ask)
    opened = service.open_document(write(tmp_path / "n.md", "porosity and permeability"))
    answer = service.ask_grounded(opened.key, "what is porosity?")
    assert answer.ok is True
    assert answer.header == GROUNDED_HEADER
    assert "Sources:" in answer.text
    assert asked == ["what is porosity?"]
    assert service.grounded_available is True


def test_a_grounded_answer_needs_an_assistant(tmp_path: Path) -> None:
    service = DocsStudioService(runner=RecordingRunner(), model_root=tmp_path)
    opened = service.open_document(write(tmp_path / "n.md", "porosity"))
    answer = service.ask_grounded(opened.key, "what is porosity?")
    assert answer.ok is False
    assert "assistant" in answer.message.lower()
    assert service.grounded_available is False


def test_a_grounded_answer_refuses_an_unknown_document(tmp_path: Path) -> None:
    service = DocsStudioService(runner=RecordingRunner(), model_root=tmp_path)
    service.set_ask(lambda _q: "answer")
    answer = service.ask_grounded("missing", "what is porosity?")
    assert answer.ok is False
    assert "no document" in answer.message.lower()


def test_a_blank_grounded_question_is_refused(tmp_path: Path) -> None:
    service = DocsStudioService(runner=RecordingRunner(), model_root=tmp_path)
    service.set_ask(lambda _q: "answer")
    opened = service.open_document(write(tmp_path / "n.md", "porosity"))
    answer = service.ask_grounded(opened.key, "   ")
    assert answer.ok is False


def test_a_summary_is_the_models_reading_not_a_cited_answer(tmp_path: Path) -> None:
    runner = RecordingRunner("The document explains porosity.")
    service = DocsStudioService(runner=runner, model_root=tmp_path)
    opened = service.open_document(write(tmp_path / "n.md", "porosity and permeability"))
    summary = service.summarize(opened.key)
    assert summary.ok is True
    assert summary.header == SUMMARY_HEADER
    assert summary.text == "The document explains porosity."
    assert runner.calls, "the vision model was really asked"
    assert "Summarise this document" in runner.calls[0][-1]["content"][0]["text"]


def test_a_summary_of_an_unknown_document_is_honest(tmp_path: Path) -> None:
    service = DocsStudioService(runner=RecordingRunner(), model_root=tmp_path)
    summary = service.summarize("missing")
    assert summary.ok is False
    assert "no document" in summary.message.lower()


def test_the_cli_summary_uses_the_same_service(tmp_path: Path, monkeypatch, capsys) -> None:
    import cli.docs as cli

    service = DocsStudioService(
        runner=RecordingRunner("The document explains porosity."), model_root=tmp_path
    )
    monkeypatch.setattr(cli, "_service", lambda: service)
    path = write(tmp_path / "n.md", "porosity")
    code = cli.main(["summary", str(path)])
    assert code == 0
    output = capsys.readouterr().out
    assert "Summary by the local vision model" in output
    assert "explains porosity" in output


def test_the_cli_grounded_answer_carries_citations(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    import cli.docs as cli

    service = DocsStudioService(runner=RecordingRunner(), model_root=tmp_path)
    service.set_ask(
        lambda _q: "Porosity is the void fraction.\n\nSources:\n  - [corpus] Reservoir rock"
    )
    monkeypatch.setattr(cli, "_service", lambda: service)
    path = write(tmp_path / "n.md", "porosity")
    code = cli.main(["grounded", str(path), "what is porosity?"])
    assert code == 0
    output = capsys.readouterr().out
    assert "Grounded answer from the project's sources" in output
    assert "Sources:" in output
