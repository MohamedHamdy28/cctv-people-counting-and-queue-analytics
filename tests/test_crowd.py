"""Invariants, not a threshold chosen to pass a particular recording."""

import hashlib

import av
import numpy as np
import pytest

from storeflow.benchmark import DEST, GROUPS, HOLDOUT, PROFILES, STORES, base_config
from storeflow.detector import exposure, info
from storeflow.engine import Engine
from storeflow.evaluate import TEST, aggregate, measure, source
from storeflow.pipeline import read


def engine(**kw):
    cfg = base_config("door")
    return Engine(
        cfg.model_copy(
            update={
                "line": ((0.5, 0.9), (0.5, 0.2)),
                "zone": [(0.3, 0.4), (0.7, 0.4), (0.7, 1), (0.3, 1)],
                "crowd": True,
                "enter_s": 0,
                **kw,
            }
        )
    )


def box(x, score=0.75, foot=0.7):
    return (x - 0.12, foot - 0.37, x + 0.12, foot, score)


def test_weak_track_birth_and_stable_crossing():
    e = engine()
    assert not e.step(0, [box(0.42, 0.21)])["tracks"]
    assert not e.step(0.1, [box(0.47, 0.18)])["tracks"]
    assert e.step(0.2, [box(0.54, 0.21)])["entries"] == 1
    for i in range(3, 10):
        f = e.step(i / 10, [box(0.54, 0.11), box(0.54, 0.11)])
        assert f["visible"] == 1 and f["entries"] == 1
    e = engine()
    for i in range(20):
        assert not e.step(i / 10, [box(0.5, 0.1)])["tracks"]


def test_short_break_weak_reacquisition_then_reversal():
    e = engine()
    for i, x in enumerate(
        [0.32, 0.39, 0.44, None, None, 0.59, 0.65, 0.62, 0.55, 0.48, 0.43]
    ):
        f = e.step(i / 10, [] if x is None else [box(x, 0.15 if i == 5 else 0.7)])
    assert f["entries"] == f["exits"] == 1
    assert f["tracks"][0]["id"] == 1
    e.gap(1.1)
    e.recover(2)
    e.step(2, [box(0.54)])
    f = e.step(2.1, [box(0.58)])
    assert f["entries"] == 1 and f["tracks"][0]["id"] == 2


def test_clipped_anchor_counts_only_in_edge_zone():
    e = engine()
    for i in range(3):
        f = e.step(i / 10, [box(0.49, foot=1), box(0.91, foot=1)])
    assert f["visible"] == 2 and f["queue"] == 1


def test_steady_filters_short_transient():
    for steady in (True, False):
        e = engine(steady=steady)
        for i, x in enumerate([0.47] * 6 + [0.53] + [0.47] * 6 + [0.54] * 6):
            f = e.step(i / 10, [box(x)])
        assert f["entries"] == (1 if steady else 2)
        assert f["exits"] == (0 if steady else 1)


def test_exposure_bounded():
    im = np.full((48, 64, 3), 196, np.uint8)
    assert exposure(im) is im
    assert exposure(im * 0).max() == 0
    assert exposure(np.full_like(im, 18)).max() == 63


@pytest.mark.parametrize("name", (*STORES, *HOLDOUT, *TEST))
def test_frozen_evidence(name):
    ref = read(f"fixtures/{name}.json")
    assert ref["source"] == "ai-assisted"
    path = source(name)
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    with av.open(str(path)) as movie:
        (stream,) = movie.streams
        assert stream.codec_context.name == "h264"
        assert (stream.width, stream.height, stream.average_rate) == (960, 540, 10)
        frame_count = stream.frames
        assert frame_count == 10 * len(ref["queue"])
    for profile, (detail, crowd) in PROFILES.items():
        run = read(DEST / f"{name}-{profile}.json")
        assert run["sha256"] == fingerprint
        assert run["summary"]["model_sha256"] == info(detail)[1]
        assert run["timing"]["frames"] == frame_count
        cfg = run["config"]
        assert cfg["line"] == ref["line"] and cfg["zone"] == ref["zone"]
        assert cfg.get("crowd", False) == crowd
        assert cfg.get("steady", False) == (profile == "steady")
        assert not cfg["coverage"] and cfg["initial"] is None
        assert run["metrics"]["queue_abs"] == sum(
            abs(s["count"] - s["predicted"]) for s in run["summary"]["audit"]
        )
        if "frames" in run:
            assert measure(run, ref) == run["metrics"]
    if name in ("entrance", "checkout"):
        sample = read(f"web/sample/{name}.json")
        file = (
            "results/guard/entrance-guard.json"
            if name == "entrance"
            else DEST / f"{name}-crowd.json"
        )
        assert measure(sample, ref) == read(file)["metrics"]


def test_pooled_counts():
    scores = read(DEST / "scores.json")
    for group, names in GROUPS.items():
        for profile in PROFILES:
            assert scores[group][profile] == aggregate(
                [scores[name][profile] for name in names]
            )
    legacy = scores["regression"]["legacy"]
    assert legacy["tp"] + legacy["missed"] == 20 and legacy["samples"] == 75
