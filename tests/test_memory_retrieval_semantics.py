"""Focused retrieval, temporal, lifecycle, and pagination regressions.

These tests use only temporary stores and synthetic records. They pin the
Phase 3-M.07 corrections: filters run before the result limit, malformed
temporal filters are rejected, pagination advances past corrupt rows, and the
read-only facade agrees with the durable database about lifecycle and ordering.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import timedelta, timezone

import pytest
from core.long_term_memory import LongTermMemory
from core.memory_management import ReadOnlyMemory
from core.memory_record import (
    VERIFICATION_SUPERSEDED,
    MemoryKind,
    now_utc,
)
from core.memory_retrieval import MemoryRetriever


@pytest.fixture()
def memory(tmp_path):
    return LongTermMemory("fayd_al_ruh", tmp_path / "memory.sqlite3")


def _corrupt(memory: LongTermMemory, record_id: str) -> None:
    connection = sqlite3.connect(memory.database.path)
    try:
        connection.execute(
            "UPDATE memories SET payload=? WHERE record_id=?",
            ("{not valid json", record_id),
        )
        connection.commit()
    finally:
        connection.close()


def _ids(records) -> set[str]:
    return {record.record_id for record in records}


# -- F-01: filters before the result limit ---------------------------------
def test_retrieval_kind_filter_applies_before_limit(memory):
    old = now_utc() - timedelta(days=30)
    target = memory.capture("target semantic", kind=MemoryKind.SEMANTIC, created_at=old)
    for index in range(120):
        memory.capture(f"target episodic {index}", kind=MemoryKind.EPISODIC)

    report = MemoryRetriever(memory).retrieve(
        "target", kinds=(MemoryKind.SEMANTIC,), limit=1, touch=False
    )

    assert [hit.record_id for hit in report.hits] == [target.record_id]


def test_retrieval_created_between_excludes_outside_records(memory):
    old = now_utc() - timedelta(days=60)
    target = memory.capture("target window", kind=MemoryKind.SEMANTIC, created_at=old)
    for index in range(120):
        memory.capture(f"target outside {index}", kind=MemoryKind.SEMANTIC)

    report = MemoryRetriever(memory).retrieve(
        "target",
        created_between=(old - timedelta(days=1), old + timedelta(days=1)),
        limit=1,
        touch=False,
    )

    assert [hit.record_id for hit in report.hits] == [target.record_id]


def test_retrieval_valid_at_excludes_expired_records(memory):
    now = now_utc()
    target = memory.capture(
        "target valid",
        kind=MemoryKind.SEMANTIC,
        created_at=now - timedelta(days=60),
        valid_from=now - timedelta(days=60),
        valid_until=now - timedelta(days=50),
    )
    for index in range(120):
        memory.capture(
            f"target expired {index}",
            kind=MemoryKind.SEMANTIC,
            valid_from=now - timedelta(days=10),
            valid_until=now - timedelta(days=5),
        )

    report = MemoryRetriever(memory).retrieve(
        "target", valid_at=now - timedelta(days=55), limit=1, touch=False
    )

    assert [hit.record_id for hit in report.hits] == [target.record_id]


def test_retrieval_tags_and_entities_filters_apply_before_limit(memory):
    old = now_utc() - timedelta(days=30)
    target = memory.capture(
        "target tagged",
        kind=MemoryKind.SEMANTIC,
        created_at=old,
        tags=("needle",),
        entities=("reservoir",),
    )
    for index in range(120):
        memory.capture(f"target untagged {index}", kind=MemoryKind.SEMANTIC)

    report = MemoryRetriever(memory).retrieve(
        "target", tags=("needle",), entities=("reservoir",), limit=1, touch=False
    )

    assert [hit.record_id for hit in report.hits] == [target.record_id]


def test_retrieval_include_archived_false_excludes_archived_and_superseded(memory):
    active = memory.capture("target active", kind=MemoryKind.SEMANTIC)
    archived = memory.capture("target archived", kind=MemoryKind.SEMANTIC)
    memory.archive(archived.record_id)
    superseded = memory.capture("target superseded", kind=MemoryKind.SEMANTIC)
    memory.database.save(replace(superseded, verification=VERIFICATION_SUPERSEDED))

    ordinary = MemoryRetriever(memory).retrieve("target", limit=10, touch=False)
    historical = MemoryRetriever(memory).retrieve(
        "target", limit=10, include_archived=True, touch=False
    )

    ordinary_ids = _ids(hit.record for hit in ordinary.hits)
    historical_ids = _ids(hit.record for hit in historical.hits)
    assert active.record_id in ordinary_ids
    assert archived.record_id not in ordinary_ids
    assert superseded.record_id not in ordinary_ids
    assert archived.record_id in historical_ids
    assert superseded.record_id in historical_ids


def test_retrieval_lifecycle_excludes_do_not_consume_the_limit(memory):
    old = now_utc() - timedelta(days=30)
    active = memory.capture("target active", kind=MemoryKind.SEMANTIC, created_at=old)
    for index in range(120):
        archived = memory.capture(
            f"target archived {index}", kind=MemoryKind.SEMANTIC
        )
        memory.archive(archived.record_id)

    report = MemoryRetriever(memory).retrieve("target", limit=1, touch=False)

    assert [hit.record_id for hit in report.hits] == [active.record_id]


# -- F-02: strict temporal validation --------------------------------------
def test_retrieval_invalid_valid_at_is_rejected(memory):
    with pytest.raises(ValueError):
        MemoryRetriever(memory).retrieve("anything", valid_at="not-a-date")


def test_retrieval_invalid_created_between_is_rejected(memory):
    now = now_utc()
    with pytest.raises(ValueError):
        MemoryRetriever(memory).retrieve("anything", created_between=(now,))
    with pytest.raises(ValueError):
        MemoryRetriever(memory).retrieve("anything", created_between=(now, "bad"))
    with pytest.raises(ValueError):
        MemoryRetriever(memory).retrieve(
            "anything", created_between=(now, now - timedelta(days=1))
        )


def test_retrieval_naive_and_aware_timestamps_compare_correctly(memory):
    target = memory.capture(
        "target naive window",
        kind=MemoryKind.SEMANTIC,
        created_at=now_utc() - timedelta(days=1),
    )
    naive_start = (now_utc() - timedelta(days=2)).replace(tzinfo=None)
    offset_end = (now_utc() + timedelta(hours=3)).astimezone(
        timezone(timedelta(hours=3))
    )

    report = MemoryRetriever(memory).retrieve(
        "target", created_between=(naive_start, offset_end), limit=1, touch=False
    )

    assert [hit.record_id for hit in report.hits] == [target.record_id]


def test_database_temporal_filters_reject_invalid_values(memory):
    with pytest.raises(ValueError):
        memory.database.list_records(valid_at="not-a-date")
    with pytest.raises(ValueError):
        memory.database.list_records(created_between=(now_utc(), now_utc() - timedelta(days=1)))
    with pytest.raises(ValueError):
        memory.database.search_terms(["anything"], valid_at="not-a-date")


# -- F-03: pagination after corrupt rows -----------------------------------
def test_all_records_continues_after_a_corrupt_page(memory):
    records = [
        memory.capture(
            f"record {index}",
            kind=MemoryKind.SEMANTIC,
            created_at=now_utc() - timedelta(seconds=index),
        )
        for index in range(101)
    ]
    _corrupt(memory, records[0].record_id)

    loaded = list(memory.all_records(kind=MemoryKind.SEMANTIC, page_size=50))

    assert len(loaded) == 100
    assert records[100].record_id in _ids(loaded)


def test_all_records_does_not_stop_when_rows_were_skipped(memory):
    records = [
        memory.capture(
            f"small page {index}",
            kind=MemoryKind.SEMANTIC,
            created_at=now_utc() - timedelta(seconds=index),
        )
        for index in range(30)
    ]
    _corrupt(memory, records[0].record_id)

    loaded = list(memory.all_records(kind=MemoryKind.SEMANTIC, page_size=10))

    assert len(loaded) == 29
    assert records[-1].record_id in _ids(loaded)


def test_readonly_snapshot_contains_records_after_a_corrupt_page(memory):
    records = [
        memory.capture(
            f"snapshot {index}",
            kind=MemoryKind.SEMANTIC,
            created_at=now_utc() - timedelta(seconds=index),
        )
        for index in range(101)
    ]
    _corrupt(memory, records[0].record_id)

    snapshot = ReadOnlyMemory(memory, page_size=50)
    loaded = snapshot.all_records(include_archived=True)

    assert len(loaded) == 100
    assert records[-1].record_id in _ids(loaded)


# -- F-04 / F-08: lifecycle and read-only consistency ----------------------
def test_readonly_memory_excludes_superseded_even_when_not_archived(memory):
    record = memory.capture("superseded but not archived", kind=MemoryKind.SEMANTIC)
    memory.database.save(replace(record, verification=VERIFICATION_SUPERSEDED))

    snapshot = ReadOnlyMemory(memory)

    assert snapshot.page(limit=10)[0] == []
    assert record.record_id in _ids(snapshot.page(include_archived=True, limit=10)[0])


def test_readonly_memory_search_terms_excludes_archived_and_superseded(memory):
    active = memory.capture("shared term active", kind=MemoryKind.SEMANTIC)
    archived = memory.capture("shared term archived", kind=MemoryKind.SEMANTIC)
    memory.archive(archived.record_id)
    superseded = memory.capture("shared term superseded", kind=MemoryKind.SEMANTIC)
    memory.database.save(replace(superseded, verification=VERIFICATION_SUPERSEDED))

    snapshot = ReadOnlyMemory(memory)
    ordinary = set(snapshot.database.search_terms(["shared"], limit=None))
    historical = set(
        snapshot.database.search_terms(["shared"], limit=None, include_archived=True)
    )

    assert active.record_id in ordinary
    assert archived.record_id not in ordinary
    assert superseded.record_id not in ordinary
    assert {active.record_id, archived.record_id, superseded.record_id} <= historical


def test_readonly_memory_ordering_matches_database_ordering(memory):
    stamp = now_utc()
    for index in range(5):
        memory.capture(
            f"ordered {index}", kind=MemoryKind.SEMANTIC, created_at=stamp
        )

    database_ids = [
        record.record_id for record in memory.database.list_records(limit=20)[0]
    ]
    snapshot_ids = [
        record.record_id for record in ReadOnlyMemory(memory).page(limit=20)[0]
    ]

    assert snapshot_ids == database_ids
