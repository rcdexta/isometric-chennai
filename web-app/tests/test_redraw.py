"""Self-repair (app/redraw.py) without the network or the database: the square it picks, what it never changes, how it
decides, and how it rewrites tiles."""

import io
import os
from typing import Any

import numpy as np
import pytest
from PIL import Image

os.environ.setdefault("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")

from app import redraw as R  # noqa: E402

BARE, SEA = (219, 213, 199), (63, 143, 184)


def flat(colour: tuple[int, int, int], mode: str = "RGBA") -> Image.Image:
    return Image.new(mode, (R.SIDE, R.SIDE), (*colour, 255) if mode == "RGBA" else colour)


def test_the_square_is_sixteen_tiles_around_the_spot_and_stays_on_the_map() -> None:
    assert R.square(5000, 5000) == (8, 8)  # tiles 8..11 cover 4096..6143: the spot is near their middle
    assert R.square(10, 10) == (0, 0)
    tx, ty = R.square(R.W - 1, R.H - 1)
    assert (tx + 4) * R.TILE >= R.W and (ty + 4) * R.TILE >= R.H and tx * R.TILE < R.W


def test_it_runs_only_with_its_secrets_and_never_in_a_rehearsal(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in R.SECRETS:
        monkeypatch.setenv(name, "x")
    monkeypatch.delenv("AGC_RUN", raising=False)
    assert R.ready()
    monkeypatch.setenv("AGC_RUN", "rehearsal")
    assert not R.ready()
    monkeypatch.delenv("AGC_RUN")
    monkeypatch.delenv("GEMINI_API_KEY")
    assert not R.ready()


def test_a_redraw_never_touches_the_outer_ring_or_water() -> None:
    art, new = flat((200, 190, 180)), flat((200, 190, 180), "RGB")
    new.paste((90, 140, 80), (R.RING, R.RING, R.SIDE - R.RING, R.SIDE - R.RING))  # the painter kept the border, as asked
    plain = flat(BARE, "RGB")
    plain.paste(SEA, (900, 900, 1200, 1200))  # a pond in the middle of the drawing
    out = np.asarray(R.blend(art, new, plain)).astype(int)
    old = np.asarray(art).astype(int)
    half = R.RING // 2
    assert (out[:half] == old[:half]).all() and (out[:, -half:] == old[:, -half:]).all()  # the ring's outer half: exactly as it was
    assert (out[1000:1100, 1000:1100] == old[1000:1100, 1000:1100]).all()  # the pond
    assert abs(out[600, 600, :3] - old[600, 600, :3]).sum() > 100  # open ground inside: repainted


def test_levelling_evens_open_ground_and_leaves_what_stands_on_it() -> None:
    art = flat((205, 197, 186))
    art.paste((170, 160, 150, 255), (700, 700, 1300, 1300))  # a square of ground a shade darker
    art.paste((60, 50, 45, 255), (980, 980, 1060, 1060))  # something dark standing on it
    out = np.asarray(R.level(art, flat(BARE, "RGB"))).astype(int)
    assert abs(out[800, 800, :3] - out[400, 400, :3]).sum() < 12  # the darker square now matches the ground around it
    assert (out[1020, 1020, :3] == (60, 50, 45)).all()
    assert (out[:100] == np.asarray(art).astype(int)[:100]).all()


def decide(monkeypatch: pytest.MonkeyPatch, fault: bool, verdicts: list[dict[str, Any]], kind: str = "Looks off") -> dict[str, Any]:
    plain = flat(BARE, "RGB")
    plain.paste(SEA, (0, 0, 400, 400))
    monkeypatch.setattr(R, "look", lambda tx, ty: (flat((200, 190, 180)), plain))
    monkeypatch.setattr(R, "inspect", lambda *a: {"fault": fault, "what": "a square"})
    monkeypatch.setattr(R, "paint", lambda *a: flat((190, 185, 170), "RGB"))
    monkeypatch.setattr(R, "judge", lambda *a: verdicts.pop(0))
    return R.consider(5000, 5000, kind, "")


def test_no_fault_seen_means_nothing_is_painted(monkeypatch: pytest.MonkeyPatch) -> None:
    assert decide(monkeypatch, False, [])["status"] == "no_fault"


def test_a_repair_is_used_only_when_it_is_better_and_kept_the_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    good, bad = {"better": True, "kept": True, "why": ""}, {"better": True, "kept": False, "why": "a building moved"}
    assert decide(monkeypatch, True, [bad, dict(good)])["status"] == "redrawn"  # the second painting passed
    res = decide(monkeypatch, True, [dict(bad), dict(bad)])
    assert res["status"] == "failed" and "a building moved" in res["what"]


def test_reports_that_are_not_about_the_painting_are_left_for_a_person(monkeypatch: pytest.MonkeyPatch) -> None:
    assert decide(monkeypatch, True, [], kind="Wrong place")["status"] == "skipped"
    monkeypatch.setattr(R, "look", lambda tx, ty: None)
    assert R.consider(5000, 5000, "Seam", "")["status"] == "skipped"


def test_a_spot_on_water_is_not_repainted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(R, "look", lambda tx, ty: (flat((60, 110, 140)), flat(SEA, "RGB")))
    assert "water" in R.consider(5000, 5000, "Looks off", "")["what"]


class FakeS3:
    """A bucket in a dict, with the three calls publish() makes."""

    class exceptions:  # noqa: N801 - boto3's own name
        class NoSuchKey(Exception):
            pass

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:  # noqa: N803 - boto3's own names
        if Key not in self.objects:
            raise self.exceptions.NoSuchKey
        return {"Body": io.BytesIO(self.objects[Key])}

    def put_object(self, Bucket: str, Key: str, Body: bytes, **_: Any) -> None:  # noqa: N803
        self.objects[Key] = Body


def test_publishing_replaces_the_tiles_rebuilds_the_ones_above_and_keeps_the_old(monkeypatch: pytest.MonkeyPatch) -> None:
    import boto3

    s3 = FakeS3()
    old = io.BytesIO()
    Image.new("RGBA", (R.TILE, R.TILE), (10, 10, 10, 255)).save(old, "WEBP")
    s3.objects[f"tiles/{R.ART}_files/{R.LMAX}/8_8.webp"] = old.getvalue()
    monkeypatch.setattr(boto3, "client", lambda *a, **k: s3)
    for name in R.SECRETS:
        monkeypatch.setenv(name, "x")
    written = R.publish(flat((200, 100, 50)), 8, 8, "abc")
    keys = set(s3.objects)
    assert {f"tiles/{R.ART}_files/{R.LMAX}/{x}_{y}.webp" for x in range(8, 12) for y in range(8, 12)} <= keys
    assert f"backups/redraws/abc/{R.LMAX}/8_8.webp" in keys and s3.objects[f"backups/redraws/abc/{R.LMAX}/8_8.webp"] == old.getvalue()
    for level in range(R.LMAX):  # one tile at least on every level up to the whole map
        assert any(k.startswith(f"tiles/{R.ART}_files/{level}/") for k in keys), level
    assert written == 16 + 4 + R.LMAX - 1  # 4 x 4, then 2 x 2, then one a level
    above = Image.open(io.BytesIO(s3.objects[f"tiles/{R.ART}_files/{R.LMAX - 1}/4_4.webp"])).convert("RGB")
    assert abs(np.asarray(above).astype(int).mean((0, 1)) - (200, 100, 50)).max() < 6  # its four children, halved
