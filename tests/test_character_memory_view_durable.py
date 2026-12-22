"""Phase 3-M.10: the unified character view includes durable memory.

These tests use a temporary data root and synthetic records only. They exercise
the real isolation policy and the real durable store; nothing here reads or writes
the user's data directory.
"""

from __future__ import annotations

import pytest
from core.character_learning import CharacterLearning
from core.character_learning_store import CharacterLearningStore
from core.character_memory_view import CharacterMemoryView, MemoryEntry, MemoryStats
from core.learning_records import SOURCE_LANGUAGE_MODEL, new_record
from core.memory_management import PersonalityMemoryRegistry, ReadOnlyMemory
from core.memory_record import MemoryKind
from core.trusted_identity import issue_trusted_actor
from core.trusted_identity_bootstrap import trusted_test_issuer


def _memory(owner: str, root):
    registry = PersonalityMemoryRegistry(data_root=root)
    return registry.owner_memory(owner, reader=owner)


def _capture(memory, kind: MemoryKind, text: str, **kwargs):
    return memory.capture(text, kind=kind, **kwargs)


def test_view_includes_durable_episodic_records(tmp_path):
    record = _capture(
        _memory("vision", tmp_path),
        MemoryKind.EPISODIC,
        "The well was cased after the reservoir was logged.",
        source="model",
        source_reference="field-note:1",
        confidence=0.8,
        importance=0.7,
        entities=("well",),
        relations=(("well", "penetrates", "reservoir"),),
        evidence_ids=("ev:1",),
    )

    entry = next(
        item
        for item in CharacterMemoryView("vision", root=tmp_path, reader="vision").entries()
        if item.record_id == record.record_id
    )
    assert entry.kind == "episodic"
    assert entry.store == "durable"
    assert entry.owner == "vision"
    assert entry.text == record.content
    assert entry.source == "model"
    assert entry.source_reference == "field-note:1"
    assert entry.confidence == pytest.approx(0.8)
    assert entry.verification == record.verification
    assert entry.entities == ("well",)
    assert entry.relations == (("well", "penetrates", "reservoir"),)
    assert entry.evidence_ids == ("ev:1",)


def test_view_includes_durable_semantic_records(tmp_path):
    record = _capture(
        _memory("vision", tmp_path),
        MemoryKind.SEMANTIC,
        "Porosity is the void fraction of a rock.",
        source="document",
        source_reference="petroleum-corpus:porosity",
    )

    view = CharacterMemoryView("vision", root=tmp_path, reader="vision")
    entry = next(item for item in view.entries() if item.record_id == record.record_id)
    assert entry.kind == "semantic"
    assert entry.memory_kind == "semantic"
    assert entry.summary == ""
    assert entry.verification == "unverified"


def test_view_includes_durable_procedural_records(tmp_path):
    record = _capture(
        _memory("vision", tmp_path),
        MemoryKind.PROCEDURAL,
        "Measure porosity, then measure permeability.",
        source="system",
    )

    entry = next(
        item
        for item in CharacterMemoryView("vision", root=tmp_path, reader="vision").entries()
        if item.record_id == record.record_id
    )
    assert entry.kind == "procedural"
    assert entry.created_at == record.created_at.isoformat()


def test_durable_stats_match_the_authorized_source_counts(tmp_path):
    memory = _memory("vision", tmp_path)
    _capture(memory, MemoryKind.EPISODIC, "episode one")
    _capture(memory, MemoryKind.EPISODIC, "episode two")
    _capture(memory, MemoryKind.SEMANTIC, "semantic one")
    _capture(memory, MemoryKind.PROCEDURAL, "procedure one")

    stats = CharacterMemoryView("vision", root=tmp_path, reader="vision").stats()
    assert stats.episodic == 2
    assert stats.semantic == 1
    assert stats.procedural == 1
    assert stats.durable_total == 4
    # The original total stays the original three-source count.
    assert stats.total == 0
    assert stats.all_total == 4


def test_existing_fact_exchange_and_learning_record_results_are_unchanged(tmp_path):
    learning = CharacterLearning("vision", root=tmp_path)
    learning.add_fact("porosity is the void fraction")
    learning.remember("what is porosity?", "the void fraction")
    store = CharacterLearningStore("vision", root=tmp_path)
    store.append(
        new_record(
            "vision",
            source_type=SOURCE_LANGUAGE_MODEL,
            knowledge="a provenance-carrying learning record",
        )
    )

    entries = CharacterMemoryView("vision", root=tmp_path, reader="vision").entries()
    kinds = [entry.kind for entry in entries]
    assert kinds[:3] == ["fact", "exchange", "record"]
    assert entries[0].text == "porosity is the void fraction"
    assert entries[1].text.startswith("Q: what is porosity?")
    assert entries[2].text == "a provenance-carrying learning record"
    assert entries[2].store == "learning_records"
    assert entries[2].verification == "pending"


def test_search_finds_an_eligible_durable_record(tmp_path):
    record = _capture(
        _memory("vision", tmp_path),
        MemoryKind.SEMANTIC,
        "Hydraulic fracturing increases permeability.",
    )
    hits = CharacterMemoryView("vision", root=tmp_path, reader="vision").search(
        "permeability"
    )
    assert any(hit.entry.record_id == record.record_id for hit in hits)


def test_recall_finds_an_eligible_durable_record(tmp_path):
    record = _capture(
        _memory("vision", tmp_path),
        MemoryKind.SEMANTIC,
        "Acid stimulation increases permeability.",
    )
    hits = CharacterMemoryView("vision", root=tmp_path, reader="vision").recall(
        "permeability"
    )
    assert any(hit.entry.record_id == record.record_id for hit in hits)


def test_archived_durable_records_are_reported_with_their_state(tmp_path):
    memory = _memory("vision", tmp_path)
    record = _capture(memory, MemoryKind.SEMANTIC, "an archived record")
    memory.archive(record.record_id)

    view = CharacterMemoryView("vision", root=tmp_path, reader="vision")
    entry = next(item for item in view.entries() if item.record_id == record.record_id)
    assert entry.archived is True
    # Entries and statistics use the same inclusion rule (all records, archived
    # ones marked), so the count cannot disagree with the listing.
    assert view.stats().semantic == 1


def test_view_retrieval_does_not_touch_durable_records(tmp_path):
    memory = _memory("vision", tmp_path)
    record = _capture(
        memory,
        MemoryKind.EPISODIC,
        "A record that must stay untouched.",
        source="model",
        source_reference="note:untouched",
        confidence=0.42,
        importance=0.37,
    )
    before = memory.get(record.record_id)
    assert before is not None

    view = CharacterMemoryView("vision", root=tmp_path, reader="vision")
    view.entries()
    view.stats()
    view.search("untouched")
    view.recall("untouched")

    after = PersonalityMemoryRegistry(data_root=tmp_path).owner_memory(
        "vision", reader="vision"
    ).get(record.record_id)
    assert after is not None
    assert after.access_count == before.access_count
    assert after.last_accessed == before.last_accessed
    assert after.verification == before.verification
    assert after.importance == before.importance


def test_cross_owner_durable_read_is_read_only(tmp_path):
    record = _capture(
        _memory("vision", tmp_path),
        MemoryKind.SEMANTIC,
        "A shareable character's durable memory.",
    )
    view = CharacterMemoryView("vision", root=tmp_path, reader="fayd_al_ruh")
    assert view.allowed is True
    assert any(entry.record_id == record.record_id for entry in view.entries())
    durable = view._durable_memory()
    assert isinstance(durable, ReadOnlyMemory)
    assert durable.touch([record.record_id]) == 0


def test_character_cannot_read_another_characters_durable_memory(tmp_path):
    _capture(_memory("vision", tmp_path), MemoryKind.SEMANTIC, "vision only")
    denied = CharacterMemoryView("vision", root=tmp_path, reader="jarvis")
    assert denied.allowed is False
    assert denied.entries() == ()
    assert denied.stats().durable_total == 0


def test_denied_view_does_not_create_the_denied_store(tmp_path):
    path = PersonalityMemoryRegistry(data_root=tmp_path).db_path("ultron")
    assert not path.exists()

    view = CharacterMemoryView("ultron", root=tmp_path, reader="jarvis")
    assert view.allowed is False
    assert view.entries() == ()
    assert view.stats().durable_total == 0
    assert not path.exists()
    assert str(tmp_path) not in view.describe()
    assert str(tmp_path) not in view.denied_reason


def test_main_model_cannot_read_natashas_durable_memory(tmp_path):
    authority = issue_trusted_actor(
        "natasha", source="test-memory-view", issuer=trusted_test_issuer()
    )
    registry = PersonalityMemoryRegistry(data_root=tmp_path, authority=authority)
    registry.owner_memory("natasha", reader="natasha").capture(
        "private memory", kind=MemoryKind.EPISODIC
    )

    denied = CharacterMemoryView(
        "natasha", root=tmp_path, reader="fayd_al_ruh"
    )
    assert denied.allowed is False
    assert denied.stats().private is True
    assert denied.entries() == ()
    assert denied._durable_memory() is None


def test_natasha_self_view_without_authority_is_denied_safely(tmp_path):
    view = CharacterMemoryView("natasha", root=tmp_path, reader="natasha")
    assert view.allowed is False
    assert "authenticated trusted actor" in view.denied_reason
    assert view.entries() == ()
    assert view.stats().allowed is False
    assert view.stats().durable_total == 0


def test_natasha_self_view_with_authority_reads_her_durable_memory(tmp_path):
    authority = issue_trusted_actor(
        "natasha", source="test-memory-view", issuer=trusted_test_issuer()
    )
    registry = PersonalityMemoryRegistry(data_root=tmp_path, authority=authority)
    record = registry.owner_memory("natasha", reader="natasha").capture(
        "her own memory", kind=MemoryKind.SEMANTIC
    )

    view = CharacterMemoryView(
        "natasha", root=tmp_path, reader="natasha", authority=authority
    )
    assert view.allowed is True
    assert any(entry.record_id == record.record_id for entry in view.entries())
    assert view.stats().semantic == 1


def test_view_operations_create_or_change_no_records(tmp_path):
    memory = _memory("vision", tmp_path)
    record = _capture(memory, MemoryKind.EPISODIC, "one durable record")
    learning = CharacterLearning("vision", root=tmp_path)
    learning.add_fact("one fact")
    learning.remember("one question", "one answer")

    before_count = memory.count(include_archived=True)
    before_facts = learning.facts()
    before_exchanges = learning.exchanges()
    view = CharacterMemoryView("vision", root=tmp_path, reader="vision")
    view.entries()
    view.stats()
    view.search("durable")
    view.recall("durable")

    reopened = _memory("vision", tmp_path)
    assert reopened.count(include_archived=True) == before_count
    assert reopened.get(record.record_id) is not None
    assert CharacterLearning("vision", root=tmp_path).facts() == before_facts
    assert CharacterLearning("vision", root=tmp_path).exchanges() == before_exchanges


def test_old_entry_and_stats_construction_still_works():
    entry = MemoryEntry(kind="fact", text="a fact")
    assert entry.to_primitive()["text"] == "a fact"
    assert entry.store == ""
    stats = MemoryStats("vision", 1, 2, 3, False)
    assert stats.total == 6
    assert stats.durable_total == 0
