"""R8-A0.10.03: the React Learning workspace drives the real Python runtime.

The tests exercise the engine, not a placeholder: the catalog is the authored
curriculum, an answer is evaluated deterministically, progress is durable, and
the same six operations reach the React client through the authenticated
same-origin HTTP route.
"""

from __future__ import annotations

import http.client
import json
from pathlib import Path
from typing import Any

import pytest
from api.desktop_routes import (
    LEARNING_ANSWER_ROUTE,
    LEARNING_CATALOG_ROUTE,
    LEARNING_LESSON_ROUTE,
    LEARNING_PROGRESS_ROUTE,
    LEARNING_RESUME_ROUTE,
    LEARNING_START_ROUTE,
)
from api.interactive_chat import InteractiveChatRuntime
from core.desktop_ui import DesktopUiServer, ui_assets, ui_status
from core.learning_runtime import (
    STATUS_COMPLETED,
    LearningRuntime,
    LearningRuntimeError,
)


def _runtime(tmp_path: Path) -> LearningRuntime:
    return LearningRuntime(root=tmp_path / "data")


def _correct_option(runtime: LearningRuntime, session: dict[str, Any]) -> str:
    stored = runtime._load(session["session_id"])
    exercise = next(
        item for item in stored.exercises if item.exercise_id == session["exercise"]["id"]
    )
    return exercise.correct_option_id


def test_catalog_is_the_authored_curriculum(tmp_path: Path) -> None:
    catalog = _runtime(tmp_path).catalog()
    assert catalog["summary"]["programs"] == 4
    assert catalog["summary"]["courses"] == 48
    assert catalog["summary"]["lessons"] == 48
    assert catalog["summary"]["exercises"] > 100
    assert {program["key"] for program in catalog["programs"]} == {
        "Foundations",
        "Earth Sciences",
        "Engineering Science",
        "Petroleum Disciplines",
    }
    math = next(course for course in catalog["courses"] if course["key"] == "math")
    assert math["title"] == "Mathematics"
    assert math["title_ar"] == "الرياضيات"
    assert math["exercise_count"] >= 1


def test_lesson_has_objectives_relations_and_corpus_references(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    math = runtime.lesson("math")
    assert math["course"]["title"] == "Mathematics"
    assert math["objectives"]
    assert math["sections"][0]["lines"]
    assert math["exercises"]
    assert all("correct_option_id" not in exercise for exercise in math["exercises"])

    petrophysics = runtime.lesson("petrophysics")
    assert petrophysics["references"]
    assert petrophysics["references"][0]["definition"]


def test_an_answer_is_evaluated_and_progress_is_durable(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    session = runtime.start("math")
    assert session["status"] == "active"
    assert session["exercise"]["prompt"]
    assert session["exercise"]["prompt_ar"]
    assert len(session["exercise"]["options"]) >= 2

    result = runtime.answer(
        session["session_id"],
        session["exercise"]["id"],
        _correct_option(runtime, session),
    )
    assert result["feedback"]["correct"] is True
    assert result["score"] == 1
    assert result["answered"] == 1
    assert result["total"] == 5
    assert result["percent"] == 20

    # A second process reading the same folder sees the same durable session.
    reread = _runtime(tmp_path)
    progress = reread.progress()
    assert progress["summary"]["sessions"] == 1
    assert progress["sessions"][0]["session_id"] == session["session_id"]
    assert reread.resume(session["session_id"])["exercise"]["id"] == "math:2"


def test_a_wrong_answer_is_reported_without_hiding_the_expected_one(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    session = runtime.start("math")
    correct = _correct_option(runtime, session)
    wrong = next(
        option["id"]
        for option in session["exercise"]["options"]
        if option["id"] != correct
    )
    result = runtime.answer(session["session_id"], session["exercise"]["id"], wrong)
    assert result["feedback"]["correct"] is False
    assert result["feedback"]["expected"]
    assert result["score"] == 0


def test_the_activity_completes_and_keeps_every_answer(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    session = runtime.start("math")
    while session["status"] != STATUS_COMPLETED:
        session = runtime.answer(
            session["session_id"],
            session["exercise"]["id"],
            _correct_option(runtime, session),
        )
    assert session["completed"] is True
    assert session["score"] == session["total"]
    assert session["percent"] == 100
    assert session["exercise"] is None
    assert runtime.progress()["summary"]["completed"] == 1


def test_unknown_course_session_and_option_are_refused(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    with pytest.raises(LearningRuntimeError) as course:
        runtime.lesson("not-a-course")
    assert course.value.code == "UNKNOWN_COURSE"
    with pytest.raises(LearningRuntimeError) as session:
        runtime.resume("LS-missing")
    assert session.value.code == "UNKNOWN_SESSION"
    started = runtime.start("math")
    with pytest.raises(LearningRuntimeError) as option:
        runtime.answer(started["session_id"], started["exercise"]["id"], "z")
    assert option.value.code == "UNKNOWN_OPTION"


def test_the_runtime_api_requires_its_session_token(tmp_path: Path) -> None:
    runtime = InteractiveChatRuntime(data_root=tmp_path)
    token, _ = runtime.open()
    assert runtime.learning_catalog(token)["summary"]["courses"] == 48
    session = runtime.learning_start(token, "math", "en")
    assert runtime.learning_progress(token)["summary"]["sessions"] == 1
    assert runtime.learning_resume(token, session["session_id"])["session_id"] == session["session_id"]
    with pytest.raises(Exception):
        runtime.learning_catalog("not-a-token")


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


def _request(operation: str, payload: dict[str, Any] | None = None) -> bytes:
    return json.dumps(
        {
            "contract_version": "1.0",
            "operation": operation,
            "request_id": "req-learning-1234",
            "timeout_ms": 60_000,
            "payload": payload or {},
        }
    ).encode("utf-8")


class _Http:
    def __init__(self, server: DesktopUiServer) -> None:
        self.host = server.host
        self.port = server.port

    def call(
        self,
        path: str,
        operation: str,
        payload: dict[str, Any] | None = None,
        *,
        cookie: str = "",
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=60)
        headers = {
            "Content-Type": "application/json",
            "Host": f"{self.host}:{self.port}",
            "Origin": f"http://{self.host}:{self.port}",
        }
        if cookie:
            headers["Cookie"] = cookie
        connection.request("POST", path, body=_request(operation, payload), headers=headers)
        response = connection.getresponse()
        raw = response.read()
        out = {key.lower(): value for key, value in response.getheaders()}
        connection.close()
        return response.status, out, json.loads(raw) if raw else {}


def test_the_http_learning_cycle_is_authenticated_and_real(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(assets=assets, port=0, data_root=tmp_path / "data")
    server.start()
    try:
        http = _Http(server)
        status, headers, payload = http.call(
            "/api/chat/new_session", "chat.new_session"
        )
        assert status == 200
        cookie = headers["set-cookie"].split(";", 1)[0]

        status, _, payload = http.call(LEARNING_CATALOG_ROUTE, "learning.catalog", cookie=cookie)
        assert status == 200
        assert payload["result"]["summary"]["courses"] == 48

        status, _, payload = http.call(
            LEARNING_LESSON_ROUTE,
            "learning.lesson",
            {"course": "math", "language": "ar"},
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["course"]["title_ar"] == "الرياضيات"
        assert payload["result"]["exercises"][0]["prompt_ar"]

        status, _, payload = http.call(
            LEARNING_START_ROUTE,
            "learning.start",
            {"course": "math", "language": "en"},
            cookie=cookie,
        )
        assert status == 200
        session = payload["result"]
        runtime = server.interactive  # the one real runtime behind the server
        assert runtime is not None
        correct = runtime._learning_runtime()._load(session["session_id"]).exercises[0].correct_option_id

        status, _, payload = http.call(
            LEARNING_ANSWER_ROUTE,
            "learning.answer",
            {
                "session_id": session["session_id"],
                "exercise_id": session["exercise"]["id"],
                "option_id": correct,
            },
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["feedback"]["correct"] is True

        status, _, payload = http.call(LEARNING_PROGRESS_ROUTE, "learning.progress", cookie=cookie)
        assert status == 200
        assert payload["result"]["summary"]["sessions"] == 1

        status, _, payload = http.call(
            LEARNING_RESUME_ROUTE,
            "learning.resume",
            {"session_id": session["session_id"]},
            cookie=cookie,
        )
        assert status == 200
        assert payload["result"]["session_id"] == session["session_id"]
    finally:
        server.stop()


def test_every_learning_route_requires_the_interactive_cookie(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(assets=assets, port=0, data_root=tmp_path / "data")
    server.start()
    try:
        http = _Http(server)
        for path, operation, payload in (
            (LEARNING_CATALOG_ROUTE, "learning.catalog", {}),
            (LEARNING_LESSON_ROUTE, "learning.lesson", {"course": "math", "language": "en"}),
            (LEARNING_START_ROUTE, "learning.start", {"course": "math", "language": "en"}),
            (
                LEARNING_ANSWER_ROUTE,
                "learning.answer",
                {"session_id": "x", "exercise_id": "x", "option_id": "a"},
            ),
            (LEARNING_PROGRESS_ROUTE, "learning.progress", {}),
            (LEARNING_RESUME_ROUTE, "learning.resume", {"session_id": "x"}),
        ):
            status, _, response = http.call(path, operation, payload)
            assert status == 401, operation
            assert response["error"]["code"] == "SESSION_REQUIRED"
    finally:
        server.stop()


def test_status_reports_the_learning_operations_without_claiming_local_api() -> None:
    status = ui_status()
    interactive = status["interactive_chat"]
    assert isinstance(interactive, dict)
    assert {
        "learning.catalog",
        "learning.lesson",
        "learning.start",
        "learning.answer",
        "learning.progress",
        "learning.resume",
    } <= set(interactive["operations"])
    assert set(interactive["routes"]) == set(interactive["operations"])
    assert status["owner_scoped_connected"] is False
