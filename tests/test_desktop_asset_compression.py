"""React Web static assets must negotiate gzip without changing their identity."""

from __future__ import annotations

import gzip
import http.client
from pathlib import Path

from core.desktop_ui import DesktopUiServer, ui_assets


def _bundle(tmp_path: Path) -> Path:
    source = tmp_path / "ui"
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True)
    index = (
        "<!doctype html><html><head>"
        '<link rel="stylesheet" href="/assets/site-abc.css">'
        "</head><body><div id=root></div>"
        '<script type="module" src="/assets/app-abc.js"></script>'
        "<!-- " + ("training workspace " * 80) + " -->"
        "</body></html>"
    )
    (dist / "index.html").write_text(index, encoding="utf-8")
    (dist / "assets" / "app-abc.js").write_bytes(
        b"export const value = 42; // repeated workspace code\n" * 80
    )
    (dist / "assets" / "site-abc.css").write_bytes(
        b".workspace { color: #123456; padding: 1rem; }\n" * 80
    )
    (dist / "assets" / "photo-abc.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 1024)
    (dist / "assets" / "already-abc.js.gz").write_bytes(
        gzip.compress(b"already compressed payload " * 50)
    )
    return source


def _get(server: DesktopUiServer, path: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    try:
        connection.request("GET", path, headers=headers or {})
        response = connection.getresponse()
        return response.status, {k.lower(): v for k, v in response.getheaders()}, response.read()
    finally:
        connection.close()


def _server(tmp_path: Path) -> DesktopUiServer:
    server = DesktopUiServer(ui_assets(ui_dir=_bundle(tmp_path)), port=0)
    server.start()
    return server


def test_gzip_is_negotiated_and_the_body_decompresses(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        raw = (Path(server.assets.dist_dir) / "assets" / "app-abc.js").read_bytes()
        status, headers, body = _get(
            server, "/assets/app-abc.js", {"Accept-Encoding": "gzip, deflate, br"}
        )
        assert status == 200
        assert headers["content-type"] == "text/javascript"
        assert headers["content-encoding"] == "gzip"
        assert int(headers["content-length"]) == len(body)
        assert len(body) < len(raw)
        assert gzip.decompress(body) == raw
        assert headers["vary"].lower() == "accept-encoding"
        assert headers["cache-control"].startswith("public")
    finally:
        server.stop()


def test_without_accept_encoding_the_body_is_identity(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        raw = (Path(server.assets.dist_dir) / "assets" / "app-abc.js").read_bytes()
        status, headers, body = _get(server, "/assets/app-abc.js")
        assert status == 200
        assert "content-encoding" not in headers
        assert body == raw
        assert int(headers["content-length"]) == len(raw)
        assert headers["vary"].lower() == "accept-encoding"
    finally:
        server.stop()


def test_gzip_q_zero_is_not_used(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        raw = (Path(server.assets.dist_dir) / "assets" / "app-abc.js").read_bytes()
        status, headers, body = _get(
            server, "/assets/app-abc.js", {"Accept-Encoding": "gzip;q=0, identity"}
        )
        assert status == 200
        assert "content-encoding" not in headers
        assert body == raw
    finally:
        server.stop()


def test_a_compressed_response_is_not_compressed_twice(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        raw = (Path(server.assets.dist_dir) / "assets" / "site-abc.css").read_bytes()
        status, headers, body = _get(
            server, "/assets/site-abc.css", {"Accept-Encoding": "gzip"}
        )
        assert status == 200
        assert headers["content-encoding"] == "gzip"
        assert body[:2] == b"\x1f\x8b"
        assert gzip.decompress(body) == raw
    finally:
        server.stop()


def test_already_compressed_and_binary_assets_stay_identity(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        precompressed = (
            Path(server.assets.dist_dir) / "assets" / "already-abc.js.gz"
        ).read_bytes()
        status, headers, body = _get(
            server, "/assets/already-abc.js.gz", {"Accept-Encoding": "gzip"}
        )
        assert status == 200
        assert "content-encoding" not in headers
        assert body == precompressed

        png = (Path(server.assets.dist_dir) / "assets" / "photo-abc.png").read_bytes()
        status, headers, body = _get(
            server, "/assets/photo-abc.png", {"Accept-Encoding": "gzip"}
        )
        assert status == 200
        assert headers["content-type"] == "image/png"
        assert "content-encoding" not in headers
        assert body == png
    finally:
        server.stop()


def test_html_is_served_as_html_with_no_store(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        status, headers, body = _get(server, "/", {"Accept-Encoding": "gzip"})
        assert status == 200
        assert headers["content-type"] == "text/html"
        assert headers["cache-control"] == "no-store"
        assert headers["content-encoding"] == "gzip"
        assert b"id=root" in gzip.decompress(body)
    finally:
        server.stop()


def test_css_and_javascript_keep_their_mime_types_and_cache_policy(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        status, headers, _ = _get(server, "/assets/site-abc.css")
        assert status == 200
        assert headers["content-type"] == "text/css"
        assert headers["cache-control"] == "public, max-age=31536000, immutable"

        status, headers, _ = _get(server, "/assets/app-abc.js")
        assert status == 200
        assert headers["content-type"] == "text/javascript"
        assert headers["cache-control"] == "public, max-age=31536000, immutable"
    finally:
        server.stop()


def test_spa_fallback_and_asset_paths_still_work(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        status, headers, body = _get(server, "/settings/workspace")
        assert status == 200
        assert headers["content-type"] == "text/html"
        assert headers["cache-control"] == "no-store"
        assert b"id=root" in body

        status, headers, body = _get(server, "/assets/app-abc.js")
        assert status == 200
        assert headers["content-type"] == "text/javascript"
        assert body
    finally:
        server.stop()


def test_head_reports_the_negotiated_encoding_without_a_body(tmp_path: Path) -> None:
    server = _server(tmp_path)
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        try:
            connection.request(
                "HEAD", "/assets/app-abc.js", headers={"Accept-Encoding": "gzip"}
            )
            response = connection.getresponse()
            headers = {k.lower(): v for k, v in response.getheaders()}
            assert response.status == 200
            assert headers["content-encoding"] == "gzip"
            assert int(headers["content-length"]) > 0
            assert response.read() == b""
        finally:
            connection.close()
    finally:
        server.stop()
