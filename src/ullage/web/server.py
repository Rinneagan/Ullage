"""ASGI entry point for ``ullage web``: the Streamlit app plus one small middleware.

Opening a page such as ``/overview`` directly (a bookmark, a reload) made the browser console
log two 404s. Streamlit's frontend cannot tell whether ``overview`` is a page or the prefix the
server is mounted under, so it first asks for ``/overview/_stcore/health`` and
``/overview/_stcore/host-config`` and only then for the root. The middleware tells the
frontend where the server is (``window.__streamlit.BACKEND_BASE_URL``, read by Streamlit's
frontend when it loads), so it asks the right address first.

Run by ``ullage web`` as ``streamlit run server.py``, which detects ``app`` below.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
from starlette.middleware import Middleware

APP_SCRIPT = Path(__file__).resolve().with_name("app.py")


def _base_url_path() -> str:
    from streamlit import config

    return (config.get_option("server.baseUrlPath") or "").strip("/")


def backend_hint(base_url_path: str = "") -> bytes:
    """Script that tells Streamlit's frontend where its server is (origin + base path)."""
    path = json.dumps(f"/{base_url_path}/" if base_url_path else "/")
    return (
        "<script>window.__streamlit = Object.assign(window.__streamlit || {}, "
        f"{{BACKEND_BASE_URL: window.location.origin + {path}}});</script>"
    ).encode()


class BackendHintMiddleware:
    """Insert :func:`backend_hint` at the top of every HTML page the server sends."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("method") != "GET" or "/_stcore/" in scope.get("path", ""):
            await self.app(scope, receive, send)
            return
        # Ask for the page uncompressed so it can be edited (pages are a few kB).
        scope = {**scope, "headers": [(k, v) for k, v in scope["headers"] if k.lower() != b"accept-encoding"]}
        start: dict | None = None
        chunks: list[bytes] = []

        async def send_edited(message) -> None:
            nonlocal start
            if message["type"] == "http.response.start":
                headers = {k.lower(): v for k, v in message.get("headers", [])}
                is_html = headers.get(b"content-type", b"").startswith(b"text/html")
                if is_html and b"content-encoding" not in headers:
                    start = message  # hold until the body is complete
                    return
                await send(message)
                return
            if start is None or message["type"] != "http.response.body":
                await send(message)
                return
            chunks.append(message.get("body", b""))
            if message.get("more_body", False):
                return
            body = b"".join(chunks).replace(b"<head>", b"<head>" + backend_hint(_base_url_path()), 1)
            headers = [(k, v) for k, v in start.get("headers", []) if k.lower() != b"content-length"]
            headers.append((b"content-length", str(len(body)).encode()))
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": body})

        await self.app(scope, receive, send_edited)


app = st.App(APP_SCRIPT, middleware=[Middleware(BackendHintMiddleware)])
