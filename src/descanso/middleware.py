from collections.abc import Awaitable, Callable, Sequence
from functools import reduce
from typing import TypeAlias, TypeVar

from .request import HttpRequest
from .response import HttpResponse

_ResultT = TypeVar("_ResultT")
Handler: TypeAlias = Callable[[HttpRequest], _ResultT]
Middleware: TypeAlias = Callable[[HttpRequest, Handler[_ResultT]], _ResultT]
SyncMiddleware: TypeAlias = Middleware[HttpResponse]
AsyncMiddleware: TypeAlias = Middleware[Awaitable[HttpResponse]]


def wrap_handler(
    handler: Handler[_ResultT],
    middlewares: Sequence[Middleware[_ResultT]],
) -> Handler[_ResultT]:
    def wrap(
        call_next: Handler[_ResultT],
        middleware: Middleware[_ResultT],
    ) -> Handler[_ResultT]:
        return lambda request: middleware(request, call_next)

    return reduce(wrap, reversed(middlewares), handler)
