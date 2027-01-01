"""The trained-model catalog and the Studio status must agree with the file.

The audit found a stale catalog detail: a present checkpoint was still described
as "no checkpoint was found", and the Studio copied that detail into its status.
These tests pin the corrected behaviour without loading a model or opening the
real data store.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from core import language_models
from gui.romance import RomanceStudioService


def test_a_present_trained_checkpoint_has_no_missing_detail(tmp_path, monkeypatch):
    checkpoint = tmp_path / "fayd-llm.npz"
    checkpoint.write_bytes(b"checkpoint")
    monkeypatch.setattr(language_models, "default_checkpoint", lambda: checkpoint)

    model = language_models._trained_model()

    assert model.available is True
    assert model.path == checkpoint
    assert model.detail == ""


def test_an_absent_trained_checkpoint_names_the_real_next_step(tmp_path, monkeypatch):
    checkpoint = tmp_path / "missing" / "fayd-llm.npz"
    monkeypatch.setattr(language_models, "default_checkpoint", lambda: checkpoint)

    model = language_models._trained_model()

    assert model.available is False
    assert model.path is None
    assert "training-center lm-train" in model.detail
    assert str(checkpoint) in model.detail


class _Router:
    def __init__(self, health):
        self._health = health

    def resolve(self):
        return SimpleNamespace(
            key="fayd-llm",
            available=True,
            path=Path("/tmp/fayd-llm.npz"),
            detail="train one with `python -m cli training-center lm-train`",
        )

    def status(self, key=None):
        return self._health


def test_studio_status_uses_the_router_health_not_a_stale_catalog_detail(tmp_path):
    router = _Router(
        SimpleNamespace(key="fayd-llm", ready=True, detail="ready", hint="")
    )
    service = RomanceStudioService(root=tmp_path, router=router)

    ready, key, note = service._model_status()

    assert ready is True
    assert key == "fayd-llm"
    assert note == "ready"


def test_studio_status_names_the_next_step_when_the_model_is_unavailable(tmp_path):
    router = _Router(
        SimpleNamespace(
            key="fayd-llm",
            ready=False,
            detail="not installed",
            hint="download it with --approve",
        )
    )
    service = RomanceStudioService(root=tmp_path, router=router)

    ready, key, note = service._model_status()

    assert ready is False
    assert key == "fayd-llm"
    assert "not installed" in note
