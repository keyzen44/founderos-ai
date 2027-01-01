"""Reject request bodies larger than the application allows.

Uploads are capped at 10 MB by their services, so the global cap leaves room for
multipart overhead. A declared length over the cap is refused immediately. For a
body without a declared length, the middleware reads up to the cap itself, answers
413 if it is exceeded, and otherwise replays the bytes to the application. The
limit is enforced here, not inside the application, because the framework turns
errors raised while reading a body into a generic 400.
"""

import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = dict(scope.get("headers", [])).get(b"content-length")
        if declared is not None:
            try:
                too_big = int(declared) > self.max_bytes
            except ValueError:
                too_big = True  # a malformed length is refused rather than guessed
            if too_big:
                await _reject(send)
                return

        chunks: list[bytes] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                break  # the client disconnected; let the application see that
            body = message.get("body", b"")
            total += len(body)
            if total > self.max_bytes:
                await _reject(send)
                return
            chunks.append(body)
            if not message.get("more_body", False):
                break

        replay = [b"".join(chunks)]

        async def replay_receive() -> Message:
            if replay:
                return {"type": "http.request", "body": replay.pop(), "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


async def _reject(send: Send) -> None:
    body = json.dumps({"error": {"code": "PAYLOAD_TOO_LARGE", "message": "The request is too large.", "details": []}}).encode()
    await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
