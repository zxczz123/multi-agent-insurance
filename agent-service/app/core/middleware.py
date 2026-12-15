"""HTTP 中间件：请求链路追踪与对话接口限流。"""

import json
import time
from collections import deque
from uuid import uuid4

import structlog
from starlette.datastructures import MutableHeaders

from app.core.logging import get_logger

logger = get_logger(__name__)


class RequestContextMiddleware:
    """为每个 HTTP 请求生成/透传 X-Request-ID，记录耗时并绑定日志上下文。"""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        request_id = (
            headers.get(b"x-request-id", b"").decode("latin-1").strip()
            or uuid4().hex[:16]
        )
        start = time.perf_counter()
        status_code = 500

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        async def send_wrapper(message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)["x-request-id"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "http_request",
                method=scope.get("method"),
                path=scope.get("path"),
                status=status_code,
                duration_ms=duration_ms,
            )
            structlog.contextvars.clear_contextvars()


class RateLimitMiddleware:
    """基于客户端 IP 的滑动窗口限流，仅作用于指定路径。"""

    def __init__(
        self,
        app,
        *,
        max_requests: int = 30,
        window_seconds: float = 60.0,
        paths: tuple[str, ...] = ("/api/v1/chat",),
    ) -> None:
        self.app = app
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.paths = paths
        self._hits: dict[str, deque[float]] = {}

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path not in self.paths:
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        key = client[0] if client else "unknown"
        now = time.monotonic()
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window_seconds:
            hits.popleft()

        if len(hits) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - hits[0])) + 1)
            body = json.dumps(
                {
                    "code": "RATE_LIMITED",
                    "message": "请求过于频繁，请稍后再试",
                    "retry_after": retry_after,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [
                        (b"content-type", b"application/json; charset=utf-8"),
                        (b"content-length", str(len(body)).encode()),
                        (b"retry-after", str(retry_after).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            logger.warning("请求被限流", path=path, client=key)
            return

        hits.append(now)
        # 定期清理过期客户端，避免字典无限增长
        if len(self._hits) > 1024:
            for client_key in list(self._hits):
                client_hits = self._hits[client_key]
                if not client_hits or now - client_hits[-1] >= self.window_seconds:
                    del self._hits[client_key]

        await self.app(scope, receive, send)
