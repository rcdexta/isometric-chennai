"""Pixel Chennai: the public map (web/dist in production), its visitor counter and fault reports, and health, all on one port."""

import asyncio
import mimetypes
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import log
from .db import pool
from .map import router as map_router

UI = Path("web/dist")
mimetypes.add_type("application/xml", ".dzi")  # the map's tile descriptors


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    pool.open(wait=False)  # health answers at once; the pool connects in the background
    yield
    pool.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def _ours(request: Request) -> bool:
    """SEC-6: a change comes from this app's own pages. A browser says where a request came from (Origin, or
    Sec-Fetch-Site when it sends no Origin), and agent.cloud isn't a public suffix, so a sibling app's page is
    "same-site" and its requests carry this app's cookies. Anything from another origin is refused; a request with
    neither header (an agent, curl, a server) isn't a browser and passes on to the session check."""
    origin = request.headers.get("origin")
    if origin:
        parsed = urlsplit(origin)
        return bool(parsed.scheme and parsed.netloc) and parsed.netloc == request.headers.get("host", "")
    site = request.headers.get("sec-fetch-site")
    return site in (None, "same-origin", "none")


@app.middleware("http")
async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    # Changes need a JSON body. Apps on agent.cloud share a site, so a neighbour's page could post a plain form here
    # with this app's cookies; a JSON body would need a CORS preflight, which this app never grants. OAuth's token and
    # revoke requests are forms by their standard, and read no cookie: only the code, verifier or token they carry count.
    # An agent's own client may say where it runs (claude.ai does) on the paths that read no cookie (AMCP-2).
    unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
    if unsafe and not _ours(request):
        response: Response = JSONResponse(
            {"error": {"code": "cross_origin", "message": "Changes come from this app\u2019s own pages."}}, 403
        )
    elif unsafe and not request.headers.get("content-type", "").startswith("application/json"):
        refusal = {"code": "json_required", "message": "Send a JSON body (Content-Type: application/json)."}
        response = JSONResponse({"error": refusal}, 415)
    else:
        try:
            response = await call_next(request)
        except Exception as e:  # noqa: BLE001 - logged once here, with its stack in a field, and answered without it
            route = request.scope.get("route")
            log.error("request failed", exc=e, method=request.method, path=getattr(route, "path", "?"))
            response = JSONResponse({"error": {"code": "internal", "message": "Something went wrong."}}, 500)
    response.headers["X-Content-Type-Options"] = "nosniff"
    # A browser that has opened the map once comes back over HTTPS on its own for half a year, whatever link it was given:
    # agent.cloud's port 80 answers 404 with no redirect (agc-feedback#382). Browsers ignore this header over plain HTTP.
    response.headers["Strict-Transport-Security"] = "max-age=15552000"
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
    return response


# Health answers as soon as the server can serve, without touching the database: agent.cloud asks every 2 seconds.
@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# The map's own API: the visitor counter and the faults people flag (app/map.py). The map is public: nobody signs in.
app.include_router(map_router)


# Only for agent.cloud's conformance suite: an error and a slow request, to prove logging and graceful shutdown.
if os.environ.get("AGENTCLOUD_CONFORMANCE") == "1":

    @app.get("/api/debug/error")
    def debug_error() -> None:
        raise RuntimeError("a deliberate failure, for the conformance suite")

    @app.get("/api/debug/slow")
    async def debug_slow(ms: int = 0) -> dict[str, bool]:
        log.info("slow request started")
        await asyncio.sleep(min(ms, 10_000) / 1000)
        return {"ok": True}


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, e: StarletteHTTPException) -> Response:
    return JSONResponse({"error": {"code": "http", "message": str(e.detail)}}, e.status_code)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError) -> Response:
    # A body that isn't JSON or doesn't fit its model: 400 in this app's error shape, naming the first problem.
    first = next(iter(e.errors()), None)
    if first is None:
        return JSONResponse({"error": {"code": "bad_request", "message": "The request isn't valid."}}, 400)
    field = "" if first["type"] == "json_invalid" else ".".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"error": {"code": "bad_request", "message": f"{field}: {first['msg']}" if field else first["msg"]}}, 400)


# The UI: its built files, and any other path is a page of it (it routes on the client).
if (UI / "assets").is_dir():  # the map page bundles no scripts, so a build may make no assets folder
    app.mount("/assets", StaticFiles(directory=UI / "assets"), name="assets")


# Admin-looking paths: the map has no page there, so a scanner's /admin gets 404, never the map page (admin-route-answers).
NOT_PAGES = {"admin", "internal", "debug", "_debug", "manage", "dashboard"}


@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)  # the viewer asks HEAD first for the AI layer
def page(path: str) -> Response:
    if path.startswith("api/") or path == "api":
        raise HTTPException(404, "No such API route.")
    if path.split("/", 1)[0] in NOT_PAGES:
        raise HTTPException(404, "Nothing here.")
    file = UI / path
    if path and file.is_file() and UI.resolve() in file.resolve().parents:
        return FileResponse(file)
    if not (UI / "index.html").is_file():
        return JSONResponse({"error": {"code": "no_ui", "message": "The UI isn't built: run npm run build."}}, 404)
    return FileResponse(UI / "index.html", media_type="text/html")
