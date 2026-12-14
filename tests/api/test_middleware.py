import json
from contextlib import asynccontextmanager, contextmanager

import pytest

from descanso import (
    AsyncMiddleware,
    JsonRPCBuilder,
    RestBuilder,
    SyncMiddleware,
)
from descanso.client import (
    AsyncClient,
    AsyncResponseWrapper,
    SyncClient,
    SyncResponseWrapper,
)
from descanso.http.requests import RequestsClient
from descanso.response import HttpResponse
from descanso.transformers.request import Header


def test_middleware_wraps_transport_between_transformers():
    events = []

    def trace(name: str) -> SyncMiddleware:
        def middleware(request, call_next):
            assert request.url == "/items/42"
            assert request.body == '{"x": 1}'
            assert str(request.headers["X-Client"]) == "ready"
            events.append(f"before {name}")
            response = call_next(request)
            assert response.body is None
            events.append(f"after {name}")
            return response

        return middleware

    rest = RestBuilder(middlewares=[trace("builder")])

    class Response(SyncResponseWrapper):
        def load_body(self):
            events.append("load")
            self.body = b'{"y": 2}'

    class Client(SyncClient):
        @rest.post(
            "/items/{key}",
            middlewares=[trace("first"), trace("second")],
        )
        def update(self, key: int, body: dict) -> dict: ...

        @contextmanager
        def send_request(self, request):
            events.append("send")
            yield Response(200, "OK")
            events.append("close")

    client = Client(
        transformers=[Header("X-Client", "ready")],
        middlewares=[trace("client")],
    )
    assert client.update(42, {"x": 1}) == {"y": 2}
    assert events == [
        "before first", "before second", "before builder", "before client",
        "send",
        "after client", "after builder", "after second", "after first",
        "load", "close",
    ]


def test_retry_closes_previous_response_before_sending_again():
    events = []
    statuses = iter([503, 200])

    def retry(request, call_next):
        response = call_next(request)
        if response.status_code == 503:
            return call_next(request)
        return response

    rest = RestBuilder(middlewares=[retry])

    class Client(SyncClient):
        @rest.get("/")
        def fetch(self) -> int: ...

        @contextmanager
        def send_request(self, request):
            status = next(statuses)
            events.append(("send", status))
            try:
                yield SyncResponseWrapper(status, "", body=b"42")
            finally:
                events.append(("close", status))

    assert Client().fetch() == 42
    assert events == [
        ("send", 503), ("close", 503), ("send", 200), ("close", 200),
    ]


def test_method_middleware_can_short_circuit_one_method():
    def cached(request, call_next):
        return HttpResponse(200, "OK", body=b'"cached"')

    def fallback(request, call_next):
        return HttpResponse(200, "OK", body=b'"fallback"')

    rest = RestBuilder()

    class Client(RequestsClient):
        @rest.get("/a", middlewares=[cached])
        def first(self) -> str: ...

        @rest.get("/b")
        def second(self) -> str: ...

    client = Client("https://example.com", None, middlewares=[fallback])
    assert client.first() == "cached"
    assert client.second() == "fallback"


@pytest.mark.asyncio
async def test_async_jsonrpc_middleware_wraps_each_attempt():
    events = []
    statuses = iter([503, 200])

    async def retry(request, call_next):
        events.append("retry")
        response = await call_next(request)
        if response.status_code == 503:
            return await call_next(request)
        return response

    def trace(name: str) -> AsyncMiddleware:
        async def middleware(request, call_next):
            events.append(f"before {name}")
            response = await call_next(request)
            events.append(f"after {name}")
            return response

        return middleware

    rpc = JsonRPCBuilder(
        middlewares=[trace("builder")],
        id_generator=lambda: "1",
    )

    class Response(AsyncResponseWrapper):
        async def aload_body(self):
            events.append("load")
            self.body = b'{"id": "1", "result": 42}'

    class Client(AsyncClient):
        @rpc("lookup", middlewares=[retry])
        async def fetch(self) -> int: ...

        @asynccontextmanager
        async def asend_request(self, request):
            assert json.loads(request.body)["method"] == "lookup"
            events.append("send")
            try:
                yield Response(next(statuses), "")
            finally:
                events.append("close")

    client = Client(middlewares=[trace("client")])
    assert await client.fetch() == 42
    assert events == [
        "retry", "before builder", "before client", "send",
        "after client", "after builder",
        "before builder", "before client", "close", "send",
        "after client", "after builder", "load", "close",
    ]


@pytest.mark.asyncio
async def test_async_middleware_error_closes_response():
    events = []

    failure = ValueError("middleware failed")

    async def fail(request, call_next):
        await call_next(request)
        raise failure

    rest = RestBuilder()

    class Client(AsyncClient):
        @rest.get("/")
        async def fetch(self) -> None: ...

        @asynccontextmanager
        async def asend_request(self, request):
            try:
                yield AsyncResponseWrapper(200, "OK")
            finally:
                events.append("close")

    with pytest.raises(ValueError, match="middleware failed") as exc_info:
        await Client(middlewares=[fail]).fetch()
    assert exc_info.value is failure
    assert events == ["close"]
