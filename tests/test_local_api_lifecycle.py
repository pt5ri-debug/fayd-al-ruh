"""Phase 4B: explicit lifecycle, configuration, and token handling.

These tests exercise the real manager, the real server, the real token file, and
real HTTP requests. A port already in use is represented by a real listening
socket, not by a mocked exception.
"""

from __future__ import annotations

import json
import os
import socket
import stat
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from api.authentication import TokenStore, TokenStoreError
from api.lifecycle import ApiLifecycleError, ApiLifecycleManager, ApiLifecycleState
from api.settings import ApiSettings, ApiSettingsError, ApiSettingsStore


def _manager(root: Path, **overrides) -> ApiLifecycleManager:
    values = {"port": 0, **overrides}
    settings = ApiSettings(enabled=True, **values)
    return ApiLifecycleManager(
        settings,
        data_root=root,
        settings_store=ApiSettingsStore(root),
    )


def _start(manager: ApiLifecycleManager):
    manager.provision_token()
    return manager.start()


def _token(root: Path) -> str:
    return json.loads((root / "local_api" / "token.json").read_text(encoding="utf-8"))["token"]


def _get(url: str, token: str | None = None) -> tuple[int, bytes]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def _wait_for(predicate, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("condition was not met before the timeout")


def test_importing_the_lifecycle_does_not_start_a_server() -> None:
    import api.lifecycle  # noqa: F401

    assert not any(thread.name == "fayd-local-api" for thread in threading.enumerate())


def test_disabled_is_the_default_and_start_is_refused(tmp_path: Path) -> None:
    manager = ApiLifecycleManager(data_root=tmp_path, settings_store=ApiSettingsStore(tmp_path))
    status = manager.status()
    assert status.enabled is False
    assert status.state == ApiLifecycleState.DISABLED.value
    assert status.running is False
    with pytest.raises(ApiLifecycleError) as raised:
        manager.start()
    assert raised.value.code == "API_DISABLED"
    assert not (tmp_path / "local_api" / "token.json").exists()


def test_explicit_start_stop_and_restart_release_the_port(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    first = _start(manager)
    assert first.running and first.ready
    port = first.port
    assert _get(f"http://127.0.0.1:{port}/health")[0] == 200
    manager.stop()
    assert manager.status().running is False
    assert manager._server is not None and manager._server._httpd is None
    second = manager.start()
    assert second.running
    third = manager.restart()
    assert third.running
    manager.stop()


def test_duplicate_start_returns_one_running_server(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    first = _start(manager)
    port = first.port
    second = manager.start()
    assert second.port == port
    assert sum(thread.name == "fayd-local-api" for thread in threading.enumerate()) == 1
    manager.stop()


def test_startup_failure_cleans_up_and_can_be_retried(tmp_path: Path) -> None:
    occupied = socket.socket()
    occupied.bind(("127.0.0.1", 0))
    occupied.listen(1)
    port = occupied.getsockname()[1]
    manager = _manager(tmp_path, port=port)
    manager.provision_token()
    try:
        with pytest.raises(ApiLifecycleError) as raised:
            manager.start()
        assert raised.value.code == "API_START_FAILED"
        status = manager.status()
        assert status.running is False
        assert status.state == ApiLifecycleState.FAILED.value
        assert manager._server is not None
        assert manager._server.session is None
        assert not any(thread.name == "fayd-local-api" for thread in threading.enumerate())
    finally:
        occupied.close()
    retried = manager.start()
    assert retried.running
    manager.stop()


def test_unexpected_server_stop_is_reported_not_hidden(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    _start(manager)
    server = manager._server
    assert server is not None and server._httpd is not None
    server._httpd.shutdown()
    _wait_for(lambda: not server.thread_alive)
    status = manager.status()
    assert status.running is False
    assert status.state == ApiLifecycleState.FAILED.value
    assert "stopped unexpectedly" in status.last_error
    manager.stop()
    assert manager.status().running is False


def test_repeated_start_stop_is_idempotent(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    manager.provision_token()
    for _ in range(3):
        manager.start()
        manager.start()
        manager.stop()
        manager.stop()
    assert manager.status().running is False


def test_settings_round_trip_and_validation(tmp_path: Path) -> None:
    store = ApiSettingsStore(tmp_path)
    settings = ApiSettings(enabled=True, host="::1", port=0, max_body_bytes=2048)
    store.save(settings)
    assert store.load() == settings
    assert store.path.is_file()
    with pytest.raises(ApiSettingsError):
        ApiSettings(host="0.0.0.0")
    with pytest.raises(ApiSettingsError):
        ApiSettings(port=-1)
    with pytest.raises(ApiSettingsError):
        ApiSettings(max_body_bytes=0)
    with pytest.raises(ApiSettingsError):
        ApiSettings(request_timeout=0)


def test_malformed_settings_fail_safely_without_starting(tmp_path: Path) -> None:
    path = tmp_path / "local_api" / "settings.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    manager = ApiLifecycleManager(data_root=tmp_path, settings_store=ApiSettingsStore(tmp_path))
    status = manager.status()
    assert status.config_valid is False
    assert status.running is False
    with pytest.raises(ApiLifecycleError) as raised:
        manager.start()
    assert raised.value.code == "API_CONFIG_INVALID"
    assert not any(thread.name == "fayd-local-api" for thread in threading.enumerate())


def test_token_is_provisioned_only_on_start_and_rotation_invalidates_the_old_one(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    assert manager.token_status().present is False
    with pytest.raises(ApiLifecycleError) as missing:
        manager.start()
    assert missing.value.code == "API_TOKEN_MISSING"
    manager.provision_token()
    manager.start()
    old = _token(tmp_path)
    assert manager.token_status().valid is True
    assert old not in manager.status().describe()
    assert old not in json.dumps(manager.status().to_primitive())
    rotated = manager.rotate_token()
    assert rotated.running
    new = _token(tmp_path)
    assert new != old
    assert _get(f"http://127.0.0.1:{rotated.port}/v1/characters", old)[0] == 401
    assert _get(f"http://127.0.0.1:{rotated.port}/v1/characters", new)[0] == 200
    manager.stop()


def test_a_stop_request_stops_a_foreground_service_without_a_signal(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    _start(manager)
    assert manager.request_stop() is True
    stopped = manager.wait(timeout=5)
    assert stopped.running is False
    assert not (tmp_path / "local_api" / "stop.request").exists()


def test_provisioning_refuses_an_existing_token_and_recovery_is_explicit(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    manager.provision_token()
    with pytest.raises(ApiLifecycleError) as existing:
        manager.provision_token()
    assert existing.value.code == "API_TOKEN_EXISTS"
    assert manager.recover().running is True
    manager.stop()
    assert manager.recover().running is True
    manager.stop()


def test_failed_rotation_leaves_the_old_token_file_untouched(tmp_path: Path) -> None:
    path = tmp_path / "local_api" / "token.json"
    store = TokenStore(path)
    old = store.load_or_create().token
    failing = TokenStore(path, token_factory=lambda _: "too-short")
    with pytest.raises(TokenStoreError):
        failing.rotate()
    assert json.loads(path.read_text(encoding="utf-8"))["token"] == old
    assert store.verify(old) is not None


def test_corrupt_token_file_is_not_silently_replaced(tmp_path: Path) -> None:
    path = tmp_path / "local_api" / "token.json"
    path.parent.mkdir(parents=True)
    path.write_text("{broken", encoding="utf-8")
    manager = _manager(tmp_path)
    with pytest.raises(ApiLifecycleError):
        manager.start()
    assert path.read_text(encoding="utf-8") == "{broken"
    assert manager.status().running is False


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_token_permissions_are_repaired_and_reported(tmp_path: Path) -> None:
    path = tmp_path / "local_api" / "token.json"
    store = TokenStore(path)
    store.load_or_create()
    path.chmod(0o644)
    status = store.status()
    assert status.present and status.valid
    assert status.permissions_repaired is True
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert status.secure is True


def test_verify_never_recreates_a_deleted_token(tmp_path: Path) -> None:
    path = tmp_path / "local_api" / "token.json"
    store = TokenStore(path)
    token = store.load_or_create().token
    path.unlink()
    assert store.verify(token) is None
    assert not path.exists()


def test_authorized_local_client_reads_the_private_token_file(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    started = _start(manager)
    path = tmp_path / "local_api" / "token.json"
    assert path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    token = json.loads(path.read_text(encoding="utf-8"))["token"]
    assert _get(f"http://127.0.0.1:{started.port}/v1/characters", token)[0] == 200
    assert token not in manager.status().describe()
    manager.stop()


def test_status_never_contains_a_token_or_a_path(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    _start(manager)
    token = _token(tmp_path)
    rendered = manager.status().describe() + json.dumps(manager.status().to_primitive())
    assert token not in rendered
    assert str(tmp_path) not in rendered
    manager.stop()


def test_configuration_changes_reset_the_old_server_and_token_path(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    _start(manager)
    changed = ApiSettings(
        enabled=True,
        host="127.0.0.1",
        port=0,
        max_body_bytes=manager.settings.max_body_bytes + 1,
    )
    status = manager.save_settings(changed)
    assert status.running is False
    assert manager._server is None
    restarted = manager.start()
    assert restarted.running
    manager.stop()


def test_enable_and_disable_never_start_the_service(tmp_path: Path) -> None:
    manager = ApiLifecycleManager(data_root=tmp_path, settings_store=ApiSettingsStore(tmp_path))
    enabled = manager.set_enabled(True)
    assert enabled.enabled and not enabled.running
    assert enabled.state == ApiLifecycleState.STOPPED.value
    disabled = manager.set_enabled(False)
    assert not disabled.enabled and not disabled.running
    assert disabled.state == ApiLifecycleState.DISABLED.value
