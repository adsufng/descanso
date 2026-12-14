from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager, AbstractContextManager
from typing import Any, Protocol

from .middleware import Middleware
from .request import HttpRequest, RequestTransformer
from .response import HttpResponse, ResponseTransformer


class Dumper(Protocol):
    def dump(self, data: Any, class_: Any) -> Any:
        raise NotImplementedError


class Loader(Protocol):
    def load(self, data: Any, class_: Any) -> Any:
        raise NotImplementedError


class BaseClient:
    def __init__(
        self,
        transformers: Sequence[RequestTransformer | ResponseTransformer] = (),
        middlewares: Sequence[Middleware] = (),
    ):
        self.middlewares = tuple(middlewares)
        self.request_transformers = [
            r for r in transformers if isinstance(r, RequestTransformer)
        ]
        self.response_transformers = [
            r for r in transformers if isinstance(r, ResponseTransformer)
        ]


class SyncResponseWrapper(HttpResponse):
    def load_body(self) -> None:
        raise NotImplementedError


class SyncClient(BaseClient):
    def send_request(
        self,
        request: HttpRequest,
    ) -> AbstractContextManager[SyncResponseWrapper]:
        raise NotImplementedError


class AsyncResponseWrapper(HttpResponse):
    async def aload_body(self) -> None:
        raise NotImplementedError


class AsyncClient(BaseClient):
    def asend_request(
        self,
        request: HttpRequest,
    ) -> AbstractAsyncContextManager[AsyncResponseWrapper]:
        raise NotImplementedError
