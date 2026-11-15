"""Pixel Chennai's own API: the visitor counter and the faults people flag on the map. The map is public: nobody signs in,
so a browser identifies itself with a random id it keeps (localStorage), and only that browser can take its report back."""

import hashlib
import json
import os
import re
import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response
from psycopg import Connection
from pydantic import BaseModel, Field, StringConstraints

from . import log
from .db import pool, tx

router = APIRouter()
SALT = os.environ.get("AGENTCLOUD_APP_URL", "pixel-chennai")  # hashes stay stable per app and say nothing on their own
LIVE_SECONDS = 60
REPORTS_PER_HOUR = 20

MapName = Literal["x", "x6"]
Kind = Literal["Seam", "Sea", "Wrong place", "Looks off", "Other"]
Sid = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")]
COLS = (
    "id::text AS id, n, x, y, kind, note, zoom, layer, status, to_char(created_at AT TIME ZONE 'Asia/Kolkata', 'YYYY-MM-DD HH24:MI') AS at"
)


def _hash(value: str) -> str:
    return hashlib.sha256(f"{SALT}|{value}".encode()).hexdigest()[:32]


def _address(request: Request) -> str:
    """AGENTS.md, the visitor's address: X-Real-IP, or the last X-Forwarded-For entry; on a mirror, the socket's peer."""
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


# ---------------------------------------------------------------- visitors


class PresenceIn(BaseModel):
    sid: Sid = Field(description="This browser's own random id for the map, from its localStorage")


def _counts(conn: Connection[Any]) -> dict[str, int]:
    row = conn.execute(
        "SELECT count(*) AS total, count(*) FILTER (WHERE last_seen > now() - make_interval(secs => %s)) AS live FROM visitors",
        (LIVE_SECONDS,),
    ).fetchone()
    assert row is not None
    return {"total": row["total"], "live": row["live"]}


@router.get("/api/presence")
def presence() -> dict[str, int]:
    """How many browsers have opened the map in all, and how many are on it now (seen in the last minute)."""
    with pool.connection() as conn:
        return _counts(conn)


@router.post("/api/presence")
def heartbeat(body: PresenceIn) -> dict[str, int]:
    """Say this browser is on the map now. Answers the visitor counts: in all, and on the map now."""
    with tx() as conn:
        conn.execute("INSERT INTO visitors (sid) VALUES (%s) ON CONFLICT (sid) DO UPDATE SET last_seen = now()", (body.sid,))
        return _counts(conn)


# ---------------------------------------------------------------- reports


class ReportIn(BaseModel):
    x: float = Field(ge=0, lt=2_000_000, description="Where, in the AI layer's pixels across the map")
    y: float = Field(ge=0, lt=2_000_000, description="Where, in the AI layer's pixels down the map")
    kind: Kind = Field(description="What looks wrong: Seam, Sea, Wrong place, Looks off or Other")
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = Field(
        default="", description="What is wrong, in a sentence"
    )
    zoom: float | None = Field(default=None, ge=0, le=1000, description="The map's zoom when it was flagged")
    layer: Literal["ai", "procedural"] = Field(default="ai", description="The layer that was showing")
    sid: Sid = Field(description="This browser's own random id, so it alone can take the report back")


class TakeBack(BaseModel):
    sid: Sid = Field(description="The id of the browser that flagged it")


def _out(row: dict[str, Any]) -> dict[str, Any]:
    return {k: row[k] for k in ("id", "n", "x", "y", "kind", "note", "zoom", "layer", "status", "at")}


@router.get("/api/issues")
def issues(map_: Annotated[MapName, Query(alias="map")] = "x") -> list[dict[str, Any]]:
    """The faults people have flagged on the map, newest first (up to 500): where, what kind, their note and what became of it."""
    with pool.connection() as conn:
        rows = conn.execute(
            f"SELECT {COLS} FROM reports WHERE map = %s AND status <> 'dismissed' ORDER BY created_at DESC LIMIT 500",  # noqa: S608 - COLS is a constant
            (map_,),
        ).fetchall()
    return [_out(r) for r in rows]


@router.post("/api/issues", status_code=201)
def report(request: Request, body: ReportIn, map_: Annotated[MapName, Query(alias="map")] = "x") -> Response:
    """Flag a fault at a spot on the map: a seam, a patch of sea, something in the wrong place, or anything that looks off."""
    address = _hash(_address(request))
    with tx() as conn:
        recent = conn.execute(
            "SELECT count(*) AS c FROM reports WHERE ip_hash = %s AND created_at > now() - interval '1 hour'", (address,)
        ).fetchone()
        if recent is not None and recent["c"] >= REPORTS_PER_HOUR:
            message = "That is a lot of reports for one hour. Please try again later."
            return JSONResponse({"error": {"code": "too_many", "message": message}}, 429)
        row = conn.execute(
            "INSERT INTO reports (map, x, y, kind, note, zoom, layer, sid_hash, ip_hash) "  # noqa: S608 - COLS is a constant
            f"VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING {COLS}",
            (map_, body.x, body.y, body.kind, body.note, body.zoom, body.layer, _hash(body.sid), address),
        ).fetchone()
    assert row is not None
    log.event("report.flagged", f"report:{row['id']}", attrs={"kind": body.kind, "map": map_})
    return JSONResponse(_out(row), 201)


@router.delete("/api/issues/{id}")
def take_back(id: str, body: TakeBack) -> Response:  # noqa: A002 - the path's own name
    """Take back a fault this browser flagged, by its id, while nobody has acted on it yet."""
    if not re.fullmatch(r"[0-9a-f-]{36}", id, re.I):
        return JSONResponse({"error": {"code": "not_found", "message": "No such report."}}, 404)
    with pool.connection() as conn:
        gone = conn.execute("DELETE FROM reports WHERE id = %s AND sid_hash = %s AND status = 'new'", (id, _hash(body.sid))).rowcount
    if not gone:
        return JSONResponse({"error": {"code": "not_found", "message": "No report of this browser's by that id."}}, 404)
    log.event("report.taken_back", f"report:{id}")
    return JSONResponse({"deleted": id})


# ---------------------------------------------------------------- self-repair (app/redraw.py)


@router.get("/api/repairs")
def repairs() -> list[dict[str, Any]]:
    """What the map did by itself with the faults people flagged, newest first (up to 100): the square it looked at
    (AI-layer pixels), whether it redrew it, found no fault, or left it for a person, and what it saw."""
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT n, status, what, x0, y0, x1, y1, to_char(coalesce(done_at, created_at) AT TIME ZONE 'Asia/Kolkata', "
            "'YYYY-MM-DD HH24:MI') AS at FROM redraws ORDER BY n DESC LIMIT 100"
        ).fetchall()
    return [dict(r) for r in rows]


_patches: tuple[float, str] = (0.0, "[]")


def patches() -> str:
    """The squares redrawn so far as JSON [[x0, y0, x1, y1, n], ...], for the page: it asks for the tiles under them
    afresh (tiles are otherwise kept by browsers for a year). Read at most once a minute; with the database away, the
    last answer stands."""
    global _patches
    now = time.monotonic()
    if now - _patches[0] > 60 and not pool.closed:  # closed: the process is starting, or this is a test with no database
        try:
            with pool.connection(timeout=2) as conn:
                rows = conn.execute("SELECT x0, y0, x1, y1, n FROM redraws WHERE status = 'redrawn' ORDER BY n DESC LIMIT 400").fetchall()
            _patches = (now, json.dumps([[r["x0"], r["y0"], r["x1"], r["y1"], r["n"]] for r in rows], separators=(",", ":")))
        except Exception as e:  # noqa: BLE001 - the page must still open
            log.warn("couldn't read the redrawn squares", error=str(e))
            _patches = (now - 50, _patches[1])  # try again in ten seconds
    return _patches[1]
