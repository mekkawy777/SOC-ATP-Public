"""Bound request size and computational traffic for the public API."""
from collections import OrderedDict
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse


class RequestLimits:
    def __init__(self, app, max_body=1_048_576, rate_per_minute=60, max_clients=2048):
        self.app = app
        self.max_body = max_body
        self.rate = rate_per_minute
        self.max_clients = max_clients
        self.clients = OrderedDict()
        self.lock = Lock()

    def allow(self, key):
        now = monotonic()
        with self.lock:
            start, hits = self.clients.pop(key, (now, 0))
            if now - start >= 60:
                start, hits = now, 0
            self.clients[key] = (start, hits + 1)
            if len(self.clients) > self.max_clients:
                self.clients.popitem(last=False)
        return hits < self.rate

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def reject(status, detail):
            headers = {"cache-control": "no-store", "x-content-type-options": "nosniff"}
            if status == 429:
                headers["retry-after"] = "60"
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(scope, receive, send)

        async def with_headers(message):
            if message["type"] == "http.response.start":
                message = dict(message)
                headers = [(k, v) for k, v in message.get("headers", [])
                           if k.lower() not in {b"x-content-type-options", b"cache-control"}]
                message["headers"] = headers + [(b"x-content-type-options", b"nosniff"),
                                                (b"cache-control", b"no-store")]
            await send(message)

        if scope["method"] != "POST":
            await self.app(scope, receive, with_headers)
            return
        client = scope.get("client")
        if self.rate and not self.allow(client[0] if client else "unknown"):
            await reject(429, "Request limit reached. Try again in one minute.")
            return
        lengths = [value for key, value in scope["headers"] if key.lower() == b"content-length"]
        if not lengths:
            await reject(411, "A bounded Content-Length is required.")
            return
        if len(lengths) != 1 or not lengths[0].isdigit() or len(lengths[0]) > 12:
            await reject(400, "Invalid Content-Length.")
            return
        if int(lengths[0]) > self.max_body:
            await reject(413, "Request exceeds 1 MiB.")
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_body:
                await reject(413, "Request exceeds 1 MiB.")
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break
        if len(body) != int(lengths[0]):
            await reject(400, "Body length does not match Content-Length.")
            return
        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, with_headers)
