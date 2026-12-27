"""An ASGI endpoint shared by FastAPI and Starlette."""

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from .common import HEADERS, check_headers, mask


async def redactions(request: Request) -> JSONResponse:
    status = check_headers(
        request.headers.get("content-type", ""),
        request.headers.get("content-length", ""),
    )
    if status:
        return JSONResponse({"error": "invalid_request"}, status, headers=HEADERS)
    data, status = await run_in_threadpool(mask, await request.body())
    return JSONResponse(data, status, headers=HEADERS)


def fastapi_app():
    from fastapi import FastAPI

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_api_route("/v1/redactions", redactions, methods=["POST"])
    return app


def starlette_app():
    from starlette.applications import Starlette
    from starlette.routing import Route

    return Starlette(routes=[Route("/v1/redactions", redactions, methods=["POST"])])
