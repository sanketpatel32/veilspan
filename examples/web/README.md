# Redact a message over HTTP

These examples use Veilspan 0.3 with the local rules. Use them with fictional data on a development machine. They demonstrate request handling and deliberately omit authentication, rate limits, persistent storage and deployment configuration.

| Framework | Entry point | How masking runs |
| --- | --- | --- |
| FastAPI | [`fastapi_app()`](asgi.py) | Await the body, then run the synchronous rules in the thread pool |
| Starlette | [`starlette_app()`](asgi.py) | Same handler as FastAPI |
| Django | [`urlpatterns`](django_views.py) | Synchronous view usable under WSGI or ASGI |
| Flask | [`app`](flask_app.py) | Synchronous view with an application request limit |

## Try FastAPI locally

Run from the Veilspan repository root using Python 3.12 or newer. This invocation installs the framework and server into an isolated environment.

```sh
uv run --isolated --with fastapi --with uvicorn uvicorn examples.web.asgi:fastapi_app --factory --host 127.0.0.1
```

From another terminal, send an invented ticket. This example uses a POSIX shell.

```sh
curl -s http://127.0.0.1:8000/v1/redactions -H 'Content-Type: application/json' -d '{"text":"Reply to lee@example.org"}'
```

```json
{"redacted_text":"Reply to [EMAIL_1]"}
```

For Starlette, replace `fastapi` with `starlette` and `fastapi_app` with `starlette_app`. For Flask, use `uv run --isolated --with flask --with waitress waitress-serve --listen=127.0.0.1:8000 examples.web.flask_app:app`. For Django, include `path("", include("examples.web.django_views"))` in your project’s URLs. Keep the normal Django authentication and CSRF middleware. The [local HTTP benchmark](../../benchmarks/README.md#http-endpoints) starts temporary servers for every example.

## Request contract

Send `POST /v1/redactions` with `Content-Type: application/json`, `Content-Length` and exactly one string field named `text`. The [shared parser](common.py) rejects duplicate keys, extra fields, invalid UTF-8 and unpaired surrogates. The limit is 16,384 bytes per request and 8,192 Unicode characters per message. Responses include `Cache-Control: no-store`.

| Status | Meaning |
| --- | --- |
| 200 | The body contains only `redacted_text`. Review for misses before sharing. |
| 400 | Malformed request or unexpected field |
| 411 | Missing length |
| 413 | Body or text exceeds the limit |
| 415 | Expected JSON |

## Integrating with an existing service

Usually the simplest option is to import `redact_text` in the existing handler and avoid a second HTTP call. Reuse immutable options across requests. Use a separate `redact_structured` result per message only if the service needs local restoration. Never include that result or its `to_dict()` output in a response.

Before accepting private data, enforce access control, rate and body limits at ingress, disable body logging in your application and monitoring tools, and handle failures without forwarding the original. Apply the byte limit before a server buffers the request. The examples require a known content length. Keep full documents intact. Recheck latency on representative messages and validate masked output independently.
