"""Deterministic motion checks. Recorded validation lives in results/lane."""

import csv
import json

import numpy as np
import pytest

from storeflow.engine import Config
from storeflow.lane import LaneMotion, assist, bands, pulses
from storeflow.pipeline import export, read, replay


def lane(**updates):
    return Config(**{**read("configs/high-left.json"), **updates})


def movement(direction=-1, count=16):
    return [(i / 4, direction * 0.15, direction * 0.15) for i in range(1, count + 1)]


def check_run(reverse=False, absent=False, confirmed=False, silent=False):
    cfg = lane(
        line=((0.7, 0.6), (0.4, 0.6)) if not reverse else ((0.4, 0.6), (0.7, 0.6)),
        lane_height=0.33,
        initial=4,
        coverage=True,
    )
    signal = LaneMotion(cfg)
    signal.segments = [
        [
            (i / 4, v if i >= 8 else 0, w if i >= 8 else 0)
            for (t, v, w) in movement()
            for i in [round(t * 4)]
        ]
    ]
    rows = []
    for i in range(17):
        foot = 0.8 - 0.025 * i if confirmed else 0.75
        if not confirmed and not silent and i >= 14:
            foot = 0.5
        box = (0.48, 0.28, 0.58, foot, 0.93)
        rows.append((i / 4, [] if absent else [box]))
    return replay("test", cfg, rows, 960, 540, 4, 4.25, "", motion=signal)


def test_corroboration_and_pulse_suppression():
    assert len(list(pulses(movement()))) == 1
    assert not list(pulses([(i / 4, 0.4, 0) for i in range(20)]))
    assert not list(pulses([(i / 4, -0.2, 0.2) for i in range(20)]))
    assert not list(pulses(movement(count=4)))
    assert not list(pulses(movement(0)))
    flow = np.zeros((240, 112, 2), np.float32)
    flow[:, :, 1] = 9
    assert bands(flow, 0.6, 0.33, 0.25) == [1, 1]
    flow[:, :56, 1] = -9
    assert bands(flow, 0.6, 0.33, 0.25) == [0, 0]
    flow[:, :, 0] = 20
    assert bands(flow, 0.6, 0.33, 0.25) == [0, 0]


@pytest.mark.parametrize(
    "reverse,kind,total", [(False, "entry", "entries"), (True, "exit", "exits")]
)
def test_new_event_updates_counters_but_never_invents_identity(
    reverse, kind, total, tmp_path
):
    run = check_run(reverse=reverse)
    (event,) = [e for e in run["events"] if e.get("source") == "lane"]
    assert (
        event["kind"] == kind and event["source"] == "lane" and event["track"] is None
    )
    assert run["summary"][total] == run["summary"]["lane_estimates"] == 1
    for f in run["frames"]:
        assert f[total] == int(f["t"] >= event["t"])
        assert f["occupancy"] == (4 if f["t"] < event["t"] else None)
    export(run, tmp_path)
    with (tmp_path / "events.csv").open() as f:
        (row,) = [r for r in csv.DictReader(f) if r["kind"] == kind]
        assert row["quality"] == "review"
        assert "Lane motion" in row["detail"]


def test_no_double_count_and_no_counts_without_a_person():
    run = check_run(confirmed=True)
    assert run["summary"]["entries"] == 1
    assert run["summary"]["lane_estimates"] == 0
    assert check_run(absent=True)["summary"]["entries"] == 0


def test_config_and_required_evidence():
    for changes in [
        dict(guard=False),
        dict(anchor=0.8),
        dict(line=[[0.4, 0.2], [0.5, 0.7]]),
        dict(line=[[0.1, 0.8], [0.8, 0.8]]),
        dict(lane_height=0),
    ]:
        with pytest.raises(ValueError):
            lane(**changes)
    cfg = lane()
    with pytest.raises(ValueError, match="matching lane"):
        assist(cfg, [], [], None)
    with pytest.raises(ValueError, match="4 fps"):
        replay("test", cfg, [(0, [])], 320, 180, 2, 0.5, "")
    assert "lane_height" not in Config(**read("configs/high.json")).model_dump()


def test_gap_resets_motion_support():
    cfg = lane()
    motion = LaneMotion(cfg)
    im = np.zeros((240, 320, 3), dtype=np.uint8)
    for t in (0, 0.05, 0.25, 0.25, 1.5, 1.75):
        motion.add(t, im)
    assert [len(s) for s in motion.segments] == [1, 1]
    assert all(not list(pulses(s)) for s in motion.segments)
    with pytest.raises(ValueError, match="higher resolution"):
        motion.add(2, im[:10])


def test_no_motion_estimate_from_another_epoch():
    cfg = lane()
    motion = LaneMotion(cfg)
    motion.segments = [movement()]
    history = [dict(t=i / 4, epoch=1, tracks=[]) for i in range(17)]
    history.append(dict(t=0.25, epoch=0, tracks=[dict(box=(0.1, 0.3, 0.2, 0.9))]))
    events = []
    assert assist(cfg, history, events, motion) == 0
    assert events == []


def test_aggregate_comparison_tracks_zone_and_gate_separately(monkeypatch, tmp_path):
    from storeflow import verify_recording as verify

    cfg = lane()
    config = tmp_path / "config.json"
    ref = tmp_path / "reference.json"
    config.write_text(cfg.model_dump_json())
    ref.write_text(
        json.dumps(
            dict(
                camera=cfg.id,
                line=cfg.line,
                zone=cfg.zone,
                crossings=[],
                queue=[dict(t=i, count=0) for i in range(3)],
            )
        )
    )
    sample = np.zeros((180, 320, 3), np.uint8)
    monkeypatch.setattr(
        verify, "frames", lambda _: ((i / 4, sample, 4, 3) for i in range(12))
    )
    runs = verify.verify(tmp_path / "local.mp4", config, ref, detector=lambda image: [])
    assert set(runs) == {"crowd", "guard", "lane"}
    assert all(r["tp"] == r["false"] == r["queue_abs"] == 0 for r in runs.values())
    assert runs["lane"]["lane_estimates"] == 0


def test_motion_at_a_silent_gate_is_review_only(tmp_path):
    run = check_run(silent=True)
    assert run["summary"]["lane_estimates"] == 0
    assert run["summary"]["lane_reviews"] == 1
    assert run["events"][0]["source"] == "lane_review"
    assert run["summary"]["entries"] == run["summary"]["exits"] == 0
    export(run, tmp_path)
    with (tmp_path / "events.csv").open() as f:
        row = next(csv.DictReader(f))
        assert row["zone"] == "line" and row["quality"] == "review"


@pytest.mark.parametrize("fps", [4.5, 5, 6, 10])
def test_noninteger_sampling_preserves_continuity(fps):
    motion = LaneMotion(lane())
    im = np.zeros((240, 320, 3), dtype=np.uint8)
    for i in range(int(fps * 4)):
        motion.add(round(i / fps, 6), im)
    assert len(motion.segments) == 1
    assert len(motion.segments[0]) == 15


def test_real_elevated_entrance_end_to_end(tmp_path, monkeypatch):
    from pathlib import Path

    from storeflow import detector, pipeline

    if not detector.DETAIL.exists():
        pytest.skip("Run make crowd-model to include the real entrance recording")
    monkeypatch.setattr(pipeline, "OUT", tmp_path)
    save = pipeline.save
    monkeypatch.setattr(pipeline, "save", lambda run: save(run, tmp_path / "test.db"))
    config = Config(**read("configs/forecourt.json"))
    run = pipeline.analyze(Path("fixtures/forecourt.mp4"), config)
    folder = tmp_path / run["id"]
    assert read(folder / "status.json")["status"] == "complete"
    published = read("results/lane/forecourt-lane.json")
    summary = read(folder / "summary.json")
    for field in (
        "model_sha256",
        "entries",
        "exits",
        "held",
        "lane_reviews",
        "lane_estimates",
        "frames",
    ):
        assert summary[field] == published["summary"][field]
    assert summary["lane_estimates"] == summary["entries"] == summary["exits"] == 0
    assert any(frame["tracks"] for frame in run["frames"])
    assert read(folder / "replay.json")["events"] == run["events"]
    assert (
        "Lane motion supplied 0 estimated crossings"
        in (folder / "report.html").read_text()
    )
    with (folder / "events.csv").open() as f:
        assert all(row["kind"] not in ("entry", "exit") for row in csv.DictReader(f))
    with (folder / "counts.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 60
    assert sum(1 for _ in pipeline.frames(folder / "annotated.mp4")) == 60
