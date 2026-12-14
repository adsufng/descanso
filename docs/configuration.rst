.. _configuration:

Configuration
**************************

Each method call runs through the following pipeline:

1. Request transformers on the method
2. Request transformers from the builder
3. Request transformers on the client
4. Middleware around the HTTP request
5. Response transformers on the method
6. Response transformers from the builder
7. Response transformers on the client

Middleware
===========================

A middleware receives the prepared ``HttpRequest`` and a ``call_next``
function. Call ``call_next(request)`` to send the request and return the
``HttpResponse`` to the caller. You can inspect the status code before
Descanso checks for errors or decodes the response body.

Pass a sequence of callables as ``middlewares`` to ``RestBuilder``,
``JsonRPCBuilder``, a method decorator or a client constructor. Middleware
runs in the order listed, starting with the method, then the builder,
then the client. Responses pass back through them in reverse order.

.. code-block:: python

    from requests import Session
    from descanso import RestBuilder
    from descanso.http.requests import RequestsClient

    def retry_once(request, call_next):
        response = call_next(request)
        if response.status_code == 503:
            return call_next(request)
        return response

    def trace(request, call_next):
        print(request.method, request.url)
        response = call_next(request)
        print(response.status_code)
        return response

    rest = RestBuilder(middlewares=[trace])

    class Client(RequestsClient):
        @rest.get("/items", middlewares=[retry_once])
        def items(self) -> list: ...

    with Session() as session:
        client = Client("https://example.com", session)
        client.items()

Here ``trace`` runs for each attempt. Calling ``call_next`` again runs
the remaining middleware and releases the previous response before sending
the next request. Retry only requests that are safe to repeat. Only the
final response goes through response transformers. A middleware can also
return an ``HttpResponse`` with a raw body directly to skip the transport.

For an asynchronous client, use ``async def`` and await ``call_next``.
For example, to trace every call on an existing client session:

.. code-block:: python

    from descanso.http.aiohttp import AiohttpClient

    async def trace_async(request, call_next):
        print(request.method, request.url)
        response = await call_next(request)
        print(response.status_code)
        return response

    client = AiohttpClient("https://example.com", session, middlewares=[trace_async])

Request configuration
===========================

Query parameters
--------------------------

To mark a method parameter as a query parameter use ``Query(name)`` transformer.

To generate a query parameter dynamically use ``Query(name, template)``. Template can be a Python Format-string or a function. E.g.

.. code-block:: python

    from descanso.transformers.request import Query
    from descanso import RestBuilder

    rest = RestBuilder()

    def offset_from_page(page: int) -> int:
        return page*10


    class Client:
        @rest.get(
            "/",
            Query("body"),
            Query("limit", lambda: 10),
            Query("offset", offset_from_page)
            Query("name_re", "{short_name}.*")
        )
        def get(self, body: int, page: int, short_name: str):
            ...


In case you are using complex objects as query parameters you might want to have sem serialized properly.

Firstly, you need to set ``Dumper`` for conversion dataclasses into simple dicts. It is done by ``query_param_dumper`` parameter of ``RestBuilder`` or method itself.

.. code-block:: python

    from adaptix import Retort
    from descanso import RestBuilder


    rest = RestBuilder(
        query_param_dumper=Retort(),  # dumper for all methods
    )


    class Client:
        @rest.get(
            "/",
            query_param_dumper=Retort(),  # change dumper for single method
        )
        def foo(self, param: Model):
            ...


The next thing is to set the algorithm putting complex data into query. It is done by ``query_param_post_dump`` param.
You can select between:

* ``FormQuery`` (default for RestBuilder) - puts each list value and object field as a separate query parameter.
* ``DelimiterQuery`` - use delimiter to join values.
* ``DeepObjectQuery`` - use the form ``param[]`` for lists and ``param[field]`` for objects
* ``PhpStyleQuery`` - similar to ``DeepObjectQuery`` but uses list indices and can handle nested objects


Headers
-----------------------------------

Headers can be simply set in the same way as query parameters. Just use ``Header()`` transformer. The difference is that no additional processing is done automatically.

.. code-block:: python

    from descanso.transformers.request import Header
    from descanso import RestBuilder

    rest = RestBuilder()

    def offset_from_page(page: int) -> int:
        return page*10


    class Client:
        token = "xxx"

        @rest.get(
            "/",
            Header("Authorization", "Bearer {self.token}"),
            Query("X-MY_HEADER", lambda: "hello"),
        )
        def get(self):
            ...

Request body
-----------------------------------

To mark different parameter as a request body use ``Body(name)``

Body is also dumped from structure using ``Dumper`` set as ``request_body_dumper``. Do not forget to provide correct type hint on a method parameter.

After dumping body is converted to plain text using ``request_body_post_dump`` which is ``JsonDump`` by default for RestBuilder

.. code-block:: python

    from adaptix import Retort
    from descanso import RestBuilder


    rest = RestBuilder(
        request_body_dumper=Retort(),
        request_body_post_dump=JsonDump(),
    )


    class Client:
        @rest.post("/", Body("data"))
        def send_data(self, data: Model) -> None:
            ...


Response configuration
===========================

Response body
-------------------------------

You can change ``response_body_pre_load`` to load raw data to python structure than processed by ``Loader``.
By default, json is loaded using ``JsonLoad`` at status codes 200, 201, 202.


You can set ``response_body_loader`` to provide a ``Loader`` instance for converting structure to you dataclass or model according to a return type hint.

.. code-block:: python

    from adaptix import Retort
    from descanso import RestBuilder
    from descanso.transformers.request import JsonLoad


    rest = RestBuilder(
        response_body_loader=Retort(),
        response_body_pre_load=JsonLoad(),
    )


    class Client:
        @rest.get("/")
        def send_data(self) -> Response:
            ...


To get full response with unprocessed body use ``HttpResponse`` as a method result type.


Status code
------------------------

Status code checking is done by an ``ErrorRaiser`` class set as a ``error_raiser`` parameter.

You can join multiple transformers using ``|`` if you want different logic.

.. code-block:: python

    rest = RestBuilder(
        error_raiser=ErrorRaiser(codes=[422], need_body=True) | ErrorRaiser()
    )


API
===========================

.. autoclass:: descanso.RestBuilder
