"""Persistence outcomes for one character's JSON learning record.

The default remains non-fatal (a chat must not stop because an optional learning
file is read-only), but a caller can now tell a durable write from an
in-memory-only one, and can retry persistence without appending the same fact or
exchange twice.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from core.character_learning import (
    PERSISTENCE_FAILED,
    PERSISTENCE_IN_MEMORY,
    PERSISTENCE_NOT_NEEDED,
    PERSISTENCE_PERSISTED,
    CharacterLearning,
    CharacterLearningPersistenceError,
)
from storage.json_store import JsonStore


def _learning(root: Path) -> CharacterLearning:
    return CharacterLearning("jarvis", root=root)


def _fail_save(*args, **kwargs):
    raise OSError("simulated disk failure")


def test_successful_write_reports_durable_success(tmp_path: Path) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("porosity is the void fraction")
    outcome = learning.last_outcome
    assert outcome is not None
    assert outcome.status == PERSISTENCE_PERSISTED
    assert outcome.persisted is True
    assert outcome.failed is False
    assert outcome.owner == "jarvis"
    assert "jarvis" in outcome.describe()


def test_failed_file_write_raises_and_rolls_back_the_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("first fact")
    before = _learning(tmp_path).facts()

    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.add_fact("second fact")
    outcome = learning.last_outcome
    assert outcome is not None
    assert outcome.status == PERSISTENCE_FAILED
    assert outcome.failed is True
    assert outcome.persisted is False
    assert outcome.error_type == "OSError"
    assert isinstance(outcome.cause, OSError)
    assert "simulated disk failure" not in outcome.describe()
    assert str(tmp_path) not in outcome.describe()
    # The old valid file survives, and the failed candidate is not published.
    assert _learning(tmp_path).facts() == before
    assert learning.facts() == before


def test_in_memory_mode_is_not_reported_as_durable(tmp_path: Path) -> None:
    learning = CharacterLearning("jarvis", in_memory=True)
    assert learning.add_fact("a runtime fact")
    outcome = learning.last_outcome
    assert outcome is not None
    assert outcome.status == PERSISTENCE_IN_MEMORY
    assert outcome.in_memory is True
    assert outcome.persisted is False
    assert outcome.ok is True


def test_duplicate_fact_reports_no_write_needed(tmp_path: Path) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("a fact")
    assert learning.add_fact("a fact") is False
    outcome = learning.last_outcome
    assert outcome is not None
    assert outcome.status == PERSISTENCE_NOT_NEEDED
    assert outcome.not_needed is True


def test_strict_write_raises_and_exposes_the_failed_outcome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError) as raised:
        learning.add_fact("strict fact", strict=True)
    outcome = raised.value.outcome
    assert outcome.failed is True
    assert outcome.error_type == "OSError"
    assert learning.last_outcome is outcome


def test_explicit_best_effort_keeps_a_pending_fact_for_flush(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    assert learning.add_fact("a fact that must survive a retry", best_effort=True) is True
    assert learning.last_outcome is not None and learning.last_outcome.failed
    assert learning.facts() == ("a fact that must survive a retry",)

    monkeypatch.undo()
    outcome = learning.flush()
    assert outcome.persisted is True
    stored = _learning(tmp_path)
    assert stored.facts() == ("a fact that must survive a retry",)
    assert stored.facts().count("a fact that must survive a retry") == 1


def test_flush_merges_another_windows_write_while_retrying(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    assert learning.add_fact("mine", best_effort=True) is True

    monkeypatch.undo()
    _learning(tmp_path).add_fact("theirs")
    outcome = learning.flush()
    assert outcome.persisted is True
    assert set(_learning(tmp_path).facts()) == {"mine", "theirs"}


def test_remember_failure_raises_and_rolls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.remember("what is porosity?", "The void fraction.")
    assert learning.exchanges() == ()
    assert learning.last_outcome is not None and learning.last_outcome.failed


def test_explicit_best_effort_remember_can_be_flushed_without_duplication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    exchange = learning.remember(
        "what is porosity?", "The void fraction.", best_effort=True
    )
    assert exchange.question == "what is porosity?"
    assert learning.last_outcome is not None and learning.last_outcome.failed
    assert len(learning.exchanges()) == 1

    monkeypatch.undo()
    assert learning.flush().persisted is True
    stored = _learning(tmp_path)
    assert len(stored.exchanges()) == 1
    assert stored.exchanges()[0].question == "what is porosity?"


def test_failed_forget_raises_and_keeps_the_fact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("keep me")
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.forget_fact("keep me")
    assert learning.facts() == ("keep me",)
    assert learning.last_outcome is not None and learning.last_outcome.failed

    monkeypatch.undo()
    assert learning.forget_fact("keep me") is True
    assert learning.facts() == ()
    assert _learning(tmp_path).facts() == ()


def test_non_raising_forget_keeps_the_fact_and_can_be_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("keep me")
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    assert learning.forget_fact("keep me", strict=False) is False
    assert learning.facts() == ("keep me",)
    assert learning.last_outcome is not None and learning.last_outcome.failed

    monkeypatch.undo()
    assert learning.forget_fact("keep me") is True
    assert learning.facts() == ()


def test_failed_clear_raises_and_keeps_the_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("a fact")
    assert learning.remember("q", "a")
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.clear()
    assert learning.facts() == ("a fact",)
    assert len(learning.exchanges()) == 1
    assert learning.last_outcome is not None and learning.last_outcome.failed

    monkeypatch.undo()
    learning.clear()
    assert learning.facts() == ()
    assert learning.exchanges() == ()
    assert _learning(tmp_path).facts() == ()


def test_non_raising_clear_keeps_the_record_and_can_be_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("a fact")
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    learning.clear(strict=False)
    assert learning.facts() == ("a fact",)
    assert learning.last_outcome is not None and learning.last_outcome.failed

    monkeypatch.undo()
    learning.clear()
    assert learning.facts() == ()


def test_non_raising_result_mode_rolls_back_and_returns_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("a fact") is True
    assert isinstance(learning.remember("q", "a"), object)
    learning.clear()
    assert learning.facts() == ()

    monkeypatch.setattr(JsonStore, "save", _fail_save)
    assert learning.add_fact("another fact", strict=False) is False
    assert "another fact" not in learning.facts()
    assert learning.last_outcome is not None and learning.last_outcome.failed


def test_owner_learning_outcomes_do_not_expose_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    assert learning.add_fact("private owner fact", strict=False) is False
    assert learning.last_outcome is not None
    primitive = learning.last_outcome.to_primitive()
    assert "path" not in primitive
    assert str(tmp_path) not in str(primitive)
    assert str(tmp_path) not in learning.last_outcome.describe()
