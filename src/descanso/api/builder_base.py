from collections.abc import Awaitable, Callable, Sequence
from typing import (
    Any,
    Concatenate,
    ParamSpec,
    Protocol,
    TypedDict,
    TypeVar,
    overload,
)

from descanso.middleware import AsyncMiddleware, SyncMiddleware
from descanso.request import RequestTransformer
from descanso.response import ResponseTransformer
from descanso.transformers.request import Url
from .method_descriptor import MethodBinder

DEFAULT_BODY_PARAM = "body"

_MethodResultT = TypeVar("_MethodResultT")
_MethodParamSpec = ParamSpec("_MethodParamSpec")


Transformer = RequestTransformer | ResponseTransformer
UrlSrc = str | Callable | Url


class BaseBuilderParams(TypedDict, total=False):
    middlewares: Sequence[SyncMiddleware | AsyncMiddleware]


_ParamsT = TypeVar("_ParamsT", bound=BaseBuilderParams)


def merge_params(defaults: _ParamsT, overrides: _ParamsT) -> _ParamsT:
    params = defaults | overrides
    if "middlewares" in overrides and "middlewares" in defaults:
        params["middlewares"] = (
            *overrides["middlewares"],
            *defaults["middlewares"],
        )
    return params


def url_transformer(url: UrlSrc) -> Url:
    if isinstance(url, Url):
        return url
    return Url(url)


class Decorator(Protocol):
    @overload
    def __call__(
        self,
        func: Callable[
            Concatenate[Any, _MethodParamSpec],
            Awaitable[_MethodResultT],
        ],
    ) -> MethodBinder[_MethodParamSpec, _MethodResultT]: ...

    @overload
    def __call__(
        self,
        func: Callable[Concatenate[Any, _MethodParamSpec], _MethodResultT],
    ) -> MethodBinder[_MethodParamSpec, _MethodResultT]: ...

    def __call__(self, *args, **kwargs):
        raise NotImplementedError
