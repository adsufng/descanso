from contextlib import AsyncExitStack, ExitStack
from inspect import getcallargs
from itertools import chain
from typing import Any

from descanso.client import (
    AsyncClient,
    AsyncResponseWrapper,
    BaseClient,
    SyncClient,
    SyncResponseWrapper,
)
from descanso.method_pipeline import MethodPipeline
from descanso.middleware import wrap_handler
from descanso.request import HttpRequest
from descanso.response import HttpResponse


def make_request(
    client: BaseClient,
    pipeline: MethodPipeline,
    args: dict[str, Any],
) -> HttpRequest:
    request = HttpRequest()
    for transformer in chain(
        pipeline.request_transformers, client.request_transformers,
    ):
        request = transformer.transform_request(
            pipeline,
            request,
            pipeline.fields_in,
            pipeline.fields_out,
            args,
        )
    return request


def make_response_sync(
    client: BaseClient,
    pipeline: MethodPipeline,
    request: HttpRequest,
    response: HttpResponse,
    args: dict[str, Any],
) -> Any:
    loaded = response.body is not None
    for transformer in chain(
        pipeline.response_transformers, client.response_transformers,
    ):
        if (
            not loaded
            and isinstance(response, SyncResponseWrapper)
            and transformer.need_response_body(response)
        ):
            response.load_body()
            loaded = True
        response = transformer.transform_response(
            pipeline,
            pipeline.fields_in,
            pipeline.fields_out,
            args,
            request,
            response,
        )
    return response.body


async def make_response_async(
    client: BaseClient,
    pipeline: MethodPipeline,
    request: HttpRequest,
    response: HttpResponse,
    args: dict[str, Any],
) -> Any:
    loaded = response.body is not None
    for transformer in chain(
        pipeline.response_transformers, client.response_transformers,
    ):
        if (
            not loaded
            and isinstance(response, AsyncResponseWrapper)
            and transformer.need_response_body(response)
        ):
            await response.aload_body()
            loaded = True
        response = transformer.transform_response(
            pipeline,
            pipeline.fields_in,
            pipeline.fields_out,
            args,
            request,
            response,
        )
    return response.body


def need_response_body(
    pipeline: MethodPipeline,
    response: HttpResponse,
) -> bool:
    for transformer in pipeline.response_transformers:
        if transformer.need_response_body(response):
            return True
    return False


class BoundSyncMethod:
    __slots__ = ("_client", "_pipeline")

    def __init__(self, pipeline: MethodPipeline, client: SyncClient) -> None:
        self._pipeline = pipeline
        self._client = client

    def __call__(self, *args, **kwargs):
        args = getcallargs(self._pipeline.func, self._client, *args, **kwargs)
        request = make_request(self._client, self._pipeline, args)
        middlewares = self._pipeline.middlewares + self._client.middlewares
        with ExitStack() as stack:
            def send(current: HttpRequest) -> HttpResponse:
                nonlocal request
                # Release the previous response before a retry.
                stack.close()
                request = current
                return stack.enter_context(self._client.send_request(current))

            response = wrap_handler(send, middlewares)(request)
            return make_response_sync(
                self._client,
                self._pipeline,
                request,
                response,
                args,
            )


class BoundAsyncMethod:
    __slots__ = ("_client", "_pipeline")

    def __init__(self, pipeline: MethodPipeline, client: AsyncClient) -> None:
        self._pipeline = pipeline
        self._client = client

    async def __call__(self, *args, **kwargs):
        args = getcallargs(self._pipeline.func, self._client, *args, **kwargs)
        request = make_request(self._client, self._pipeline, args)
        middlewares = self._pipeline.middlewares + self._client.middlewares
        async with AsyncExitStack() as stack:
            async def send(current: HttpRequest) -> HttpResponse:
                nonlocal request
                # Release the previous response before a retry.
                await stack.aclose()
                request = current
                return await stack.enter_async_context(
                    self._client.asend_request(current),
                )

            response = await wrap_handler(send, middlewares)(request)
            return await make_response_async(
                self._client,
                self._pipeline,
                request,
                response,
                args,
            )
