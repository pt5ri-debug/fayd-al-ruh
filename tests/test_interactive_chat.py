"""R8-A0.10.01: the React conversation reaches the real Python engine.

These tests exercise the whole interactive boundary, not a mock of it:

* the runtime answers a message with the project's own conversation service;
* a follow-up keeps the conversation context;
* selecting another character changes the mouth that answers the next turn;
* the HTTP server mints an HttpOnly cookie, requires the workspace origin, and
  refuses a missing session, a private character, and an unreachable service;
* the preview surface still refuses every bridge/interactive route.

The real end-to-end HTTP test uses the project's built bundle when it is
available; otherwise it builds the same tiny fixture the desktop-UI tests use,
so the test runs in a source checkout and in CI alike.
"""

from __future__ import annotations

import http.client
import json
from pathlib import Path
from typing import Any

import pytest
from api.desktop_routes import (
    CHARACTERS_DETAIL_ROUTE,
    CHARACTERS_LIST_AVAILABLE_ROUTE,
    CHARACTERS_REMEMBER_ROUTE,
    CHARACTERS_RUNTIME_ROUTE,
    CHARACTERS_SELECT_ROUTE,
    CHAT_GET_SESSION_ROUTE,
    CHAT_NEW_SESSION_ROUTE,
    CHAT_SEND_MESSAGE_ROUTE,
    INTERACTIVE_ROUTES,
    KNOWLEDGE_ASK_ROUTE,
)
from api.interactive_chat import (
    InteractiveChatError,
    InteractiveChatRuntime,
)
from core.desktop_ui import DesktopUiServer, ui_assets, ui_status

from api import interactive_chat


def _source(tmp_path: Path) -> Path:
    source = tmp_path / "ui"
    (source / "src").mkdir(parents=True, exist_ok=True)
    (source / "package.json").write_text('{"name":"test-ui"}', encoding="utf-8")
    (source / "src" / "main.tsx").write_text("export {}\n", encoding="utf-8")
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('ui')\n", encoding="utf-8")
    return source


def _request(operation: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "contract_version": "1.0",
        "operation": operation,
        "request_id": "req-12345678",
        "timeout_ms": 60_000,
        "payload": payload or {},
    }


class _Http:
    def __init__(self, server: DesktopUiServer) -> None:
        self.host = server.host
        self.port = server.port
        self.origin = f"http://{self.host}:{self.port}"

    def call(
        self,
        path: str,
        operation: str,
        payload: dict[str, Any] | None = None,
        *,
        cookie: str = "",
        origin: str | None = None,
        method: str = "POST",
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=60)
        body = json.dumps(_request(operation, payload))
        headers = {
            "Content-Type": "application/json",
            "Host": f"{self.host}:{self.port}",
            "Origin": self.origin if origin is None else origin,
        }
        if cookie:
            headers["Cookie"] = cookie
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        headers_out = {key.lower(): value for key, value in response.getheaders()}
        connection.close()
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {}
        return response.status, headers_out, parsed


def _cookie(headers: dict[str, str]) -> str:
    return headers.get("set-cookie", "").split(";", 1)[0]


def test_runtime_answers_and_keeps_the_conversation_context(tmp_path: Path) -> None:
    runtime = InteractiveChatRuntime(data_root=tmp_path)
    token, opened = runtime.open()
    assert opened["character"] == "jarvis"
    assert any(row["key"] == "fayd_al_ruh" for row in opened["characters"])
    assert any(row["key"] == "natasha" and row["available"] is False for row in opened["characters"])

    first = runtime.send(token, "What is porosity?", "jarvis")
    assert len(first["history"]) == 2
    assert first["history"][0]["role"] == "user"
    assert first["history"][1]["role"] == "assistant"
    assert "porosity" in first["history"][1]["text"].lower()
    assert first["citations"]

    second = runtime.send(token, "What does it measure?", "jarvis")
    assert len(second["history"]) == 4
    assert second["conversation_id"] == first["conversation_id"]


def test_a_knowledge_answer_is_grounded_and_does_not_touch_the_chat(tmp_path: Path) -> None:
    runtime = InteractiveChatRuntime(data_root=tmp_path)
    token, _ = runtime.open()
    first = runtime.send(token, "What is porosity?", "jarvis")
    assert len(first["history"]) == 2

    service = runtime._sessions[token].service
    assert service is not None
    conversations_before = service.mode.memory.conversations()
    answer = runtime.ask_knowledge(token, "What is the relationship between porosity and permeability?")
    assert answer["answer_text"]
    assert answer["citations"]
    assert isinstance(answer["relation_facts"], list)
    assert isinstance(answer["confidence"], float)
    assert 0.0 <= answer["confidence"] <= 1.0

    # The knowledge question ran in its own temporary conversation: the user's
    # chat history is exactly what it was before the question, and the temporary
    # conversation is discarded rather than left in the process.
    session = runtime.history(token)
    assert len(session["history"]) == 2
    assert session["history"][1]["text"] == first["history"][1]["text"]
    assert service.mode.memory.conversations() == conversations_before


def test_selecting_the_project_model_changes_the_answer_model(tmp_path: Path) -> None:
    runtime = InteractiveChatRuntime(data_root=tmp_path)
    token, _ = runtime.open()
    selected = runtime.select(token, "fayd_al_ruh")
    assert selected["character"] == "fayd_al_ruh"
    reply = runtime.send(token, "What is porosity?", "fayd_al_ruh")
    assert reply["answer_model"]
    assert "Fayd Al-Ruh" in reply["answer_model"]


def test_a_private_character_is_refused_before_a_service_is_built(tmp_path: Path) -> None:
    built: list[str] = []

    def factory() -> object:
        built.append("built")
        raise AssertionError("a private character must not build a service")

    runtime = InteractiveChatRuntime(data_root=tmp_path, service_factory=factory)
    token, _ = runtime.open()
    with pytest.raises(InteractiveChatError) as raised:
        runtime.select(token, "natasha")
    assert raised.value.code == "PRIVATE_CHARACTER"
    assert built == []


def test_a_missing_engine_and_a_failed_answer_are_honest(tmp_path: Path) -> None:
    def factory() -> object:
        raise RuntimeError("engine unavailable")

    runtime = InteractiveChatRuntime(data_root=tmp_path, service_factory=factory)
    token, _ = runtime.open()
    with pytest.raises(InteractiveChatError) as raised:
        runtime.send(token, "hello", "jarvis")
    assert raised.value.code == "CONVERSATION_UNAVAILABLE"
    assert raised.value.status == 503

    class _Broken:
        def use_character(self, _key: str) -> None:
            return None

        def ask(self, _text: str) -> object:
            raise RuntimeError("no answer")

        def save(self) -> None:
            return None

    broken = InteractiveChatRuntime(data_root=tmp_path, service_factory=lambda: _Broken())
    token, _ = broken.open()
    with pytest.raises(InteractiveChatError) as raised:
        broken.send(token, "hello", "jarvis")
    assert raised.value.code == "ANSWER_FAILED"
    assert raised.value.status == 500


def test_empty_and_oversized_messages_are_refused(tmp_path: Path) -> None:
    runtime = InteractiveChatRuntime(data_root=tmp_path)
    token, _ = runtime.open()
    with pytest.raises(InteractiveChatError) as empty:
        runtime.send(token, "   ", "jarvis")
    assert empty.value.code == "EMPTY_MESSAGE"
    with pytest.raises(InteractiveChatError) as long:
        runtime.send(token, "x" * (interactive_chat.MAX_MESSAGE_CHARS + 1), "jarvis")
    assert long.value.code == "MESSAGE_TOO_LONG"
    with pytest.raises(InteractiveChatError) as unknown:
        runtime.send(token, "hello", "not-a-character")
    assert unknown.value.code == "UNKNOWN_CHARACTER"


def test_the_http_round_trip_is_authenticated_and_keeps_context(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(assets=assets, port=0, data_root=tmp_path / "data")
    server.start()
    try:
        http = _Http(server)

        status, headers, payload = http.call(CHAT_NEW_SESSION_ROUTE, "chat.new_session")
        assert status == 200
        assert payload["ok"] is True
        assert payload["result"]["character"] == "jarvis"
        set_cookie = headers["set-cookie"]
        assert "HttpOnly" in set_cookie
        assert "SameSite=Strict" in set_cookie
        assert "Path=/api/" in set_cookie
        assert "token" not in set_cookie.lower()
        cookie = _cookie(headers)

        status, _, payload = http.call(
            CHAT_SEND_MESSAGE_ROUTE,
            "chat.send_message",
            {"message": "What is porosity?", "character": "jarvis"},
            cookie=cookie,
        )
        assert status == 200
        assert payload["ok"] is True
        history = payload["result"]["history"]
        assert len(history) == 2
        assert "porosity" in history[1]["text"].lower()
        assert payload["result"]["citations"]

        status, _, payload = http.call(
            CHAT_SEND_MESSAGE_ROUTE,
            "chat.send_message",
            {"message": "What does it measure?", "character": "jarvis"},
            cookie=cookie,
        )
        assert status == 200
        assert len(payload["result"]["history"]) == 4

        status, _, payload = http.call(
            KNOWLEDGE_ASK_ROUTE,
            "knowledge.ask",
            {"question": "What is the relationship between porosity and permeability?"},
            cookie=cookie,
        )
        assert status == 200
        assert payload["ok"] is True
        assert payload["result"]["answer_text"]
        assert payload["result"]["citations"]

        # D-C still closes the raw corpus search route.
        status, _, _ = http.call(
            "/api/knowledge/search",
            "knowledge.search",
            {"query": "porosity"},
            cookie=cookie,
        )
        assert status == 404

        status, _, payload = http.call(
            CHAT_GET_SESSION_ROUTE,
            "chat.get_session",
            cookie=cookie,
        )
        assert status == 200
        assert len(payload["result"]["history"]) == 4

        status, _, payload = http.call(
            CHARACTERS_LIST_AVAILABLE_ROUTE,
            "characters.list_available",
            cookie=cookie,
        )
        assert status == 200
        assert any(row["key"] == "jarvis" for row in payload["result"]["characters"])

        status, _, payload = http.call(
            CHARACTERS_SELECT_ROUTE,
            "characters.select",
            {"character": "natasha"},
            cookie=cookie,
        )
        assert status == 403
        assert payload["error"]["code"] == "PRIVATE_CHARACTER"

        status, _, payload = http.call(
            CHAT_SEND_MESSAGE_ROUTE,
            "chat.send_message",
            {"message": "hello", "character": "jarvis"},
        )
        assert status == 401
        assert payload["error"]["code"] == "SESSION_REQUIRED"

        status, _, _ = http.call(
            CHAT_SEND_MESSAGE_ROUTE,
            "chat.send_message",
            {"message": "hello", "character": "jarvis"},
            cookie=cookie,
            origin="http://evil.example",
        )
        assert status == 403

        status, _, _ = http.call(CHAT_NEW_SESSION_ROUTE, "chat.new_session", method="GET")
        assert status == 405
    finally:
        server.stop()


def test_the_characters_runtime_reads_and_writes_through_the_authenticated_bridge(
    tmp_path: Path,
) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(assets=assets, port=0, data_root=tmp_path / "data")
    server.start()
    try:
        http = _Http(server)
        status, headers, payload = http.call(CHAT_NEW_SESSION_ROUTE, "chat.new_session")
        assert status == 200
        cookie = _cookie(headers)

        status, _, payload = http.call(
            CHARACTERS_RUNTIME_ROUTE,
            "characters.runtime",
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["active"] == "jarvis"
        assert len(payload["result"]["characters"]) == 8
        assert any(
            row["key"] == "natasha" and row["private"] is True
            for row in payload["result"]["characters"]
        )

        status, _, payload = http.call(
            CHARACTERS_DETAIL_ROUTE,
            "characters.detail",
            {"character": "jarvis", "query": ""},
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["memory"]["allowed"] is True
        assert payload["result"]["learning"]["allowed"] is True
        assert payload["result"]["config"]["name"]

        status, _, payload = http.call(
            CHARACTERS_REMEMBER_ROUTE,
            "characters.remember",
            {"character": "jarvis", "fact": "The user works with core samples."},
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["created"] is True
        assert any(
            entry["text"] == "The user works with core samples."
            for entry in payload["result"]["memory"]["entries"]
        )

        status, _, payload = http.call(
            CHARACTERS_DETAIL_ROUTE,
            "characters.detail",
            {"character": "natasha", "query": ""},
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["memory"]["allowed"] is False
        assert payload["result"]["memory"]["entries"] == []
        assert payload["result"]["learning"]["allowed"] is False
        assert payload["result"]["learning"]["records"] == []

        status, _, payload = http.call(
            CHARACTERS_REMEMBER_ROUTE,
            "characters.remember",
            {"character": "natasha", "fact": "a private fact"},
            cookie=cookie,
        )
        assert status == 403
        assert payload["error"]["code"] == "PRIVATE_CHARACTER"

        for path, operation, payload in (
            (CHARACTERS_RUNTIME_ROUTE, "characters.runtime", {}),
            (CHARACTERS_DETAIL_ROUTE, "characters.detail", {"character": "jarvis", "query": ""}),
            (CHARACTERS_REMEMBER_ROUTE, "characters.remember", {"character": "jarvis", "fact": "x"}),
        ):
            status, _, body = http.call(path, operation, payload)
            assert status == 401
            assert body["error"]["code"] == "SESSION_REQUIRED"
    finally:
        server.stop()


def test_the_preview_refuses_every_interactive_route(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(host="0.0.0.0", port=0, assets=assets, static_only=True)
    server.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        body = json.dumps(_request("chat.new_session"))
        connection.request(
            "POST",
            CHAT_NEW_SESSION_ROUTE,
            body=body,
            headers={
                "Content-Type": "application/json",
                "Host": f"127.0.0.1:{server.port}",
                "Origin": f"http://127.0.0.1:{server.port}",
            },
        )
        response = connection.getresponse()
        assert response.status == 404
        response.read()
        connection.close()
    finally:
        server.stop()


def test_status_names_the_interactive_surface_without_claiming_the_local_api(tmp_path: Path) -> None:
    status = ui_status()
    interactive = status["interactive_chat"]
    assert isinstance(interactive, dict)
    assert interactive["available"] is True
    assert interactive["state_changing"] is True
    assert set(interactive["operations"]) == {
        "chat.new_session",
        "chat.send_message",
        "chat.get_session",
        "chat.list_sessions",
        "characters.list_available",
        "characters.select",
        "characters.runtime",
        "characters.detail",
        "characters.remember",
        "knowledge.ask",
        "learning.catalog",
        "learning.lesson",
        "learning.start",
        "learning.answer",
        "learning.progress",
        "learning.resume",
    }
    assert set(interactive["routes"]) == set(interactive["operations"])
    assert set(INTERACTIVE_ROUTES) == set(interactive["routes"].values())
    assert status["owner_scoped_connected"] is False
    assert "local_api" in status
