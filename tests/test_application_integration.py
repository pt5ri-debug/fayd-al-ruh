"""The application-wide service and workflow integration (R8-A0.09.05)."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from core.application_integration import (
    SERVICE_KEYS,
    STATUS_DEFERRED,
    STATUS_READY,
    WORKFLOW_KEYS,
    ApplicationIntegrationService,
    IntegrationReport,
)
from gui.maintenance import MaintenanceService

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _service(root: str | Path | None = None) -> ApplicationIntegrationService:
    return ApplicationIntegrationService(
        root=root,
        project_root=PROJECT_ROOT,
    )


def test_service_statuses_cover_every_application_layer() -> None:
    with TemporaryDirectory() as folder:
        report = _service(folder).status()
    keys = tuple(service.key for service in report.services)
    assert keys == SERVICE_KEYS
    assert report.workflows == ()
    assert report.generated_at


def test_status_does_not_create_a_memory_store() -> None:
    with TemporaryDirectory() as folder:
        report = _service(folder).status()
        assert not (Path(folder) / "memory").exists()
        assert not (Path(folder) / "learning").exists()
    memory = next(service for service in report.services if service.key == "memory")
    assert memory.status != STATUS_READY
    assert "No durable memory" in memory.detail


def test_governance_is_deferred_and_not_a_failure() -> None:
    with TemporaryDirectory() as folder:
        report = _service(folder).status()
    governance = next(service for service in report.services if service.key == "governance")
    assert governance.status == STATUS_DEFERRED
    assert governance.blocked_by == "D-07"
    assert governance.operational
    assert report.ok


def test_character_catalog_reads_the_real_registry() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("characters.catalog")
    assert result.status == STATUS_READY
    assert result.data["count"] == 8
    assert "Jarvis" in result.evidence


def test_grounded_answer_workflow_returns_citations() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("conversation.answer")
    assert result.status == STATUS_READY
    assert cast(int, result.data["citations"]) >= 1
    assert cast(int, result.data["characters"]) > 0


def test_memory_and_learning_context_workflow_is_wired() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("conversation.context")
        assert (Path(folder) / "memory").exists()
    assert result.status == STATUS_READY
    assert result.data["memory_available"] is True
    assert result.data["learning_available"] is True
    assert "natasha" in str(result.data["deferred"])


def test_docs_studio_reads_a_real_document() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("studio.docs")
    assert result.status == STATUS_READY
    assert cast(int, result.data["characters"]) > 0


def test_presentation_workflow_builds_and_exports_in_a_temporary_store() -> None:
    with TemporaryDirectory() as folder:
        root = Path(folder)
        result = _service(root).run_workflow("studio.presentation")
        assert not (root / "presentations").exists()
    assert result.status == STATUS_READY
    assert result.data["written"] is True
    assert cast(int, result.data["slides"]) >= 2
    assert cast(int, result.data["drafted"]) >= 2
    assert result.data["engine"] in {"pptx", "stdlib"}


def test_docs_workflow_answers_with_citations() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("studio.docs.answer")
    assert result.status == STATUS_READY
    assert result.data["cited"] is True
    assert cast(int, result.data["characters"]) > 0


def test_romance_workflow_reads_the_real_model_state() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("studio.romance.model")
    assert result.status in {STATUS_READY, "degraded"}
    assert "key" in result.data


def test_cognition_workflow_searches_and_walks_the_graph() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("cognition.knowledge")
    assert result.status == STATUS_READY
    assert cast(int, result.data["concepts"]) >= 1
    assert result.data["causal"] is True


def test_privacy_workflow_refuses_every_private_owner() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("privacy.boundaries")
    assert result.status == STATUS_READY
    assert result.data["private_owners"] == ["natasha"]
    assert result.data["refused"] == ["natasha"]


def test_surfaces_workflow_reports_three_independent_interfaces() -> None:
    with TemporaryDirectory() as folder:
        result = _service(folder).run_workflow("surfaces.independent")
    assert result.status == STATUS_READY
    assert result.data["surfaces"] == ["tkinter", "react-web", "react-desktop"]


def test_verify_runs_every_workflow_and_serialises() -> None:
    with TemporaryDirectory() as folder:
        report = _service(folder).verify()
    assert tuple(item.key for item in report.workflows) == WORKFLOW_KEYS
    assert report.ok
    payload = report.as_dict()
    decoded: dict[str, Any] = json.loads(json.dumps(payload))
    assert decoded["ok"] is True
    assert cast(list[dict[str, Any]], decoded["services"])[0]["key"] == "python-core"


def test_cli_verify_reports_the_same_verdict(capsys) -> None:
    from cli.integration import main

    with TemporaryDirectory() as folder:
        code = main(["--root", folder, "verify", "--json"])
    output = json.loads(capsys.readouterr().out)
    assert code == 0
    assert output["ok"] is True
    assert len(output["services"]) == len(SERVICE_KEYS)
    assert len(output["workflows"]) == len(WORKFLOW_KEYS)


def test_cli_single_workflow_command(capsys) -> None:
    from cli.integration import main

    with TemporaryDirectory() as folder:
        code = main(["--root", folder, "characters", "--json"])
    output = json.loads(capsys.readouterr().out)
    assert code == 0
    assert output["key"] == "characters.catalog"
    assert output["status"] == "ready"


def test_cli_matrix_has_every_row(capsys) -> None:
    from cli.integration import main

    with TemporaryDirectory() as folder:
        code = main(["--root", folder, "matrix", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert code == 0
    assert len(rows) == len(SERVICE_KEYS) + len(WORKFLOW_KEYS)


def test_maintenance_service_exposes_the_same_report() -> None:
    with TemporaryDirectory() as folder:
        report = MaintenanceService(folder).integration_report(verify=False)
    assert isinstance(report, IntegrationReport)
    assert tuple(service.key for service in report.services) == SERVICE_KEYS


def test_chat_service_runs_a_real_studio_and_import_under_its_data_root(tmp_path: Path) -> None:
    """The service's Studios and imports write under its own root, not the checkout."""
    from gui.service import ChatService

    service = ChatService(data_root=tmp_path)
    studio = service.presentation
    report = studio.build_from_schedule(
        "Porosity and permeability",
        "Day 1: Porosity\n- Definition\n- Measurement\nDay 2: Permeability",
        text=(
            "Porosity is the fraction of a rock's bulk volume that is void. "
            "Permeability is the ability of a rock to transmit a fluid."
        ),
    )
    assert report.drafted >= 2
    studio.approve_slides(report.project_id)
    studio.approve_content(report.project_id)
    exported = studio.export(report.project_id, overwrite=True)
    path = Path(exported.path)
    assert path.exists()
    assert path.parent == tmp_path / "presentations"
    assert path.suffix == ".pptx"

    imported = service._importer.import_text(
        "Porosity is the void fraction of a reservoir rock.",
        title="integration note",
    )
    assert imported.ok
    assert imported.records >= 1
    assert (tmp_path / "knowledge_base").exists()


def test_cli_accepts_the_root_before_or_after_the_subcommand() -> None:
    """A value given before the subcommand must not be overwritten by its default."""
    from cli.integration import _parser

    before = _parser().parse_args(["--root", "/tmp/fayd-check", "verify"])
    after = _parser().parse_args(["verify", "--root", "/tmp/fayd-check"])
    assert before.root == after.root == "/tmp/fayd-check"
    assert _parser().parse_args(["verify"]).root is None


def test_knowledge_check_finds_the_real_index_file_name(tmp_path: Path) -> None:
    """The index is `index.sqlite`, not an invented name; a built one reads ready."""
    root = tmp_path / "knowledge_base"
    root.mkdir()
    (root / "index.sqlite").write_text("", encoding="utf-8")
    status = _service(tmp_path)._check_knowledge()
    assert status.status == STATUS_READY
    assert "index.sqlite" in status.evidence
