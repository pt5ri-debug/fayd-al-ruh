"""Phase 4B CLI: status, validation, enable/disable, and token operations."""

from __future__ import annotations

import json
from pathlib import Path

from cli.api import main


def _run(root: Path, *args: str) -> int:
    return main(["--data-root", str(root), *args])


def test_status_is_disabled_and_does_not_expose_a_token(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "status") == 0
    output = capsys.readouterr().out
    assert "disabled" in output
    assert "token.json" not in output
    assert not (tmp_path / "local_api" / "token.json").exists()


def test_enable_and_disable_are_explicit_and_do_not_start(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "enable") == 0
    assert "enabled" in capsys.readouterr().out
    assert not (tmp_path / "local_api" / "token.json").exists()
    assert _run(tmp_path, "disable") == 0
    assert "disabled" in capsys.readouterr().out


def test_configuration_validation_and_invalid_port(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "validate") == 0
    assert "valid" in capsys.readouterr().out.lower()
    assert _run(tmp_path, "configure", "--port", "70000") == 2
    assert "Invalid" in capsys.readouterr().err


def test_configure_saves_non_secret_settings(tmp_path: Path, capsys) -> None:
    assert (
        _run(
            tmp_path,
            "configure",
            "--enable",
            "--port",
            "0",
            "--max-body-bytes",
            "4096",
            "--json",
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["enabled"] is True
    assert payload["port"] == 0
    saved = json.loads((tmp_path / "local_api" / "settings.json").read_text(encoding="utf-8"))
    assert saved["max_body_bytes"] == 4096
    assert saved["token_path"] == ""


def test_validate_json_never_returns_the_token_path(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "validate", "--json") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["valid"] is True
    assert "token_path" not in payload["settings"]


def test_validate_only_does_not_save(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "configure", "--port", "0", "--validate-only") == 0
    assert not (tmp_path / "local_api" / "settings.json").exists()


def test_token_provisioning_is_explicit_and_never_prints_the_secret(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "token-provision") == 2
    assert "approve" in capsys.readouterr().err.lower()
    assert _run(tmp_path, "token-provision", "--approve") == 0
    output = capsys.readouterr().out
    token = json.loads((tmp_path / "local_api" / "token.json").read_text(encoding="utf-8"))["token"]
    assert token not in output
    assert "Authentication: present" in output


def test_enabled_start_requires_a_token(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "enable") == 0
    capsys.readouterr()
    assert _run(tmp_path, "start") == 3
    assert "token" in capsys.readouterr().err.lower()


def test_token_rotation_requires_approval_and_never_prints_the_secret(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "token-rotate") == 2
    assert "approve" in capsys.readouterr().err.lower()
    assert _run(tmp_path, "token-rotate", "--approve") == 0
    output = capsys.readouterr().out
    token = json.loads((tmp_path / "local_api" / "token.json").read_text(encoding="utf-8"))["token"]
    assert token not in output
    assert "Authentication: present" in output


def test_token_status_is_safe(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "token-status") == 0
    output = capsys.readouterr().out
    assert "not provisioned" in output
    assert str(tmp_path) not in output


def test_stop_is_safe_when_no_service_runs(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "stop") == 0
    output = capsys.readouterr().out
    assert "Stop requested" in output
    assert (tmp_path / "local_api" / "stop.request").exists()


def test_start_refuses_a_disabled_service(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "start") == 3
    assert "disabled" in capsys.readouterr().err.lower()


def test_status_json_has_no_path_or_token(tmp_path: Path, capsys) -> None:
    assert _run(tmp_path, "status", "--json") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["enabled"] is False
    assert "token" in payload
    assert "path" not in json.dumps(payload)
    assert str(tmp_path) not in json.dumps(payload)
