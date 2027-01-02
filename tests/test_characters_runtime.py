"""R8-A0.10.04: the live Characters runtime over the project's own services.

These tests exercise the real manager, the real memory view, and the real
learning store. They assert that the runtime reports what exists, refuses what
is private before a store is opened, and writes a fact the live mouth can read.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from gui.characters_runtime import CharactersRuntime, CharactersRuntimeError


def _runtime(tmp_path: Path) -> CharactersRuntime:
    return CharactersRuntime(data_root=tmp_path / "data")


def test_catalog_reports_all_eight_live_owners(tmp_path: Path) -> None:
    snapshot = _runtime(tmp_path).catalog()
    assert snapshot.active == "jarvis"
    assert len(snapshot.characters) == 8
    rows = {row.key: row for row in snapshot.characters}
    assert rows["jarvis"].mouth == "sources"
    assert rows["jarvis"].ready is True
    assert rows["fayd_al_ruh"].mouth == "model"
    assert rows["natasha"].private is True
    assert rows["natasha"].available is False
    assert rows["natasha"].ready is False
    assert rows["natasha"].reason


def test_detail_returns_the_real_configuration_memory_and_learning(tmp_path: Path) -> None:
    detail = _runtime(tmp_path).detail("jarvis")
    assert detail["character"]["key"] == "jarvis"
    assert detail["config"]["name"]
    assert detail["config"]["personality"]["preferred_language"]
    assert detail["memory"]["allowed"] is True
    assert detail["learning"]["allowed"] is True
    assert set(detail["memory"]["stats"]) >= {"facts", "exchanges", "records"}


def test_remember_writes_a_fact_the_memory_view_then_reads(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    result = runtime.remember("jarvis", "The user works with core samples.")
    assert result["created"] is True
    assert result["memory"]["stats"]["facts"] >= 1
    assert any(
        entry["text"] == "The user works with core samples."
        for entry in result["memory"]["entries"]
    )
    detail = runtime.detail("jarvis")
    assert any(
        entry["text"] == "The user works with core samples."
        for entry in detail["memory"]["entries"]
    )
    duplicate = runtime.remember("jarvis", "The user works with core samples.")
    assert duplicate["created"] is False


def test_a_private_character_is_refused_before_its_store_is_opened(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    detail = runtime.detail("natasha")
    assert detail["memory"]["allowed"] is False
    assert detail["memory"]["entries"] == []
    assert detail["learning"]["allowed"] is False
    assert detail["learning"]["records"] == []
    with pytest.raises(CharactersRuntimeError) as raised:
        runtime.remember("natasha", "a private fact")
    assert raised.value.code == "PRIVATE_CHARACTER"
    assert raised.value.status == 403


def test_an_over_long_fact_is_refused(tmp_path: Path) -> None:
    with pytest.raises(CharactersRuntimeError) as too_long:
        _runtime(tmp_path).remember("jarvis", "x" * 2_001)
    assert too_long.value.code == "FACT_TOO_LONG"
    assert too_long.value.status == 400


def test_unknown_character_and_blank_fact_are_refused(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    with pytest.raises(CharactersRuntimeError) as unknown:
        runtime.detail("not-a-character")
    assert unknown.value.code == "UNKNOWN_CHARACTER"
    with pytest.raises(CharactersRuntimeError) as blank:
        runtime.remember("jarvis", "   ")
    assert blank.value.code == "EMPTY_FACT"


def test_the_conversation_summary_is_read_from_the_real_service(tmp_path: Path) -> None:
    class _Conversation:
        id = "conv-1"
        messages = (
            SimpleNamespace(role="user"),
            SimpleNamespace(role="assistant"),
            SimpleNamespace(role="system"),
        )

    service = SimpleNamespace(mode=SimpleNamespace(conversation=_Conversation()))
    snapshot = _runtime(tmp_path).catalog(active="jarvis", service=service)
    assert snapshot.conversation == {
        "id": "conv-1",
        "messages": 2,
        "active_character": "jarvis",
    }
