"""Deterministic transport and counting checks. No model or network needed."""

import json
import sqlite3
import threading
from time import monotonic

import numpy as np
import pytest

from storeflow import live, live_sim
from storeflow.engine import Config, Engine
from storeflow.live_reader import Deduplicator, Reader, authorized_url

TEST_URL = "rtsp://127.0.0.1/test"


@pytest.mark.parametrize(
    "url",
    ["http://localhost/", "file:///example", "rtsp://", "rtsp://a:65536", "rtsp://a\n"],
)
def test_invalid_sources_are_rejected_without_echoing(url):
    with pytest.raises(ValueError) as err:
        authorized_url(url)
    assert url not in str(err.value)


def image(n):
    return np.full((9, 16, 3), n, np.uint8)


def test_replay_guard_for_repeated_pts_and_recent_frames():
    guard = Deduplicator()
    assert guard.accept(10, image(0))
    assert guard.accept(11, image(1))
    assert not guard.accept(11, image(2))
    assert not guard.accept(9, image(3))
    assert not guard.accept(None, image(3))
    guard.reset()
    assert not guard.accept(0, image(0))
    assert not guard.accept(1, image(1))
    assert guard.accept(2, image(2))
    # Static pixels are normal in a continuous stream with advancing media time.
    assert guard.accept(3, image(2))


def test_reader_backpressure_timeout_and_stale_frames():
    reader = Reader(TEST_URL, threading.Event())
    reader.offer(monotonic(), 0, image(0))
    reader.offer(monotonic(), 1, image(1))
    assert reader.dropped == 1 and reader.take()[0].image[0, 0, 0] == 1
    reader.offer(monotonic() - 10, 2, image(2))
    frame, state, _ = reader.take()
    assert frame is None and state == "stale" and reader.dropped == 2
    reader.offer(monotonic(), 3, image(3))
    reader.disconnect("offline")
    assert reader.pending is None and reader.dropped == 3


def config():
    return Config(
        id="door",
        name="Door",
        zone=[(0, 0), (1, 0), (1, 1), (0, 1)],
        line=((0, 0.5), (1, 0.5)),
        coverage=True,
        initial=0,
        confirm=1,
        enter_s=0,
        threshold=1,
        hold=1.0,
    )


def test_replay_cannot_add_alerts_or_bridge_a_gap():
    engine, guard = Engine(config()), Deduplicator()
    person = (0.4, 0.1, 0.6, 0.45, 0.9)
    for t in [0, 1, 2]:
        assert guard.accept(t, image(t))
        engine.step(t, [person])
    assert engine.alert and engine.above == 2
    guard.reset()
    engine.gap(2.8)
    for t in [0, 1, 2]:
        if guard.accept(t, image(t)):
            engine.step(3 + t, [person])
    assert guard.accept(3, image(3))
    engine.recover(9)
    first = engine.step(9, [(0.4, 0.2, 0.6, 0.55, 0.9)])
    assert first["above"] == 2 and not first["alert"]
    assert first["entries"] == first["exits"] == 0 and first["occupancy"] is None
    assert [e["kind"] for e in engine.events] == ["alert", "gap", "clear", "recovery"]


@pytest.mark.parametrize("length, factor", [(20, 6.45), (30, 4.3), (140, 1)])
@pytest.mark.parametrize("fps", [3, 4])
def test_publisher_only_advances_the_recording(length, factor, fps, monkeypatch):
    calls = []
    monkeypatch.setattr(
        live_sim.subprocess, "check_output", lambda command: str(length)
    )
    monkeypatch.setattr(
        live_sim.subprocess, "run", lambda command, check: calls.append(command)
    )
    assert live_sim.prepare("source.mp4", "test.mp4", 125, fps) == factor
    (args,) = calls
    assert args.count("-i") == 1 and "-stream_loop" not in args
    assert args[args.index("-vf") + 1] == (
        f"settb=AVTB,setpts={factor:.8f}*(PTS-STARTPTS),fps={fps}"
    )
    assert "-an" in args and args[args.index("-map_metadata") + 1] == "-1"


@pytest.mark.parametrize("fps", [3, 4])
def test_resume_seeks_to_the_next_keyframe(fps, monkeypatch):
    from contextlib import ExitStack

    launched = []
    monkeypatch.setattr(
        live_sim.subprocess,
        "Popen",
        lambda args, **kwargs: launched.append(args),
    )
    sim = live_sim.Simulator.__new__(live_sim.Simulator)
    sim.stack = ExitStack()
    sim.fps = fps
    sim.files = {"door": "recording.mp4"}
    sim.urls = {"door": TEST_URL}
    sim.children = {}
    sim.restored = {"door": threading.Event()}
    offset = 37.12
    sim.publish("door", offset)
    (call,) = launched
    start = float(call[call.index("-ss") + 1])
    assert offset <= start < offset + live_sim.KEYFRAME_INTERVAL / fps
    frame = start * fps / live_sim.KEYFRAME_INTERVAL
    assert frame == pytest.approx(round(frame))


def test_uncovered_recording_stays_unknown_even_with_a_start_count(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(live, "OUT", tmp_path)
    settings = config().model_copy(update={"coverage": False, "initial": 5})
    clock = live.Clock()
    cam = live.Camera(
        "door", settings, TEST_URL, lambda img: [], threading.Event(), clock, "test"
    )
    cam.can_correct = True
    cam.frames.append(cam.engine.step(0, []))
    cam.engine.gap(1)
    cam.engine.recover(2)
    cam.frames.append(cam.engine.step(2, []))
    for mode in ["live", "recorded"]:
        snapshot = live.snapshot("test", {"door": cam}, clock, [], True, mode, 3)
        assert snapshot["mode"] == mode and snapshot["source"] == "loopback-recordings"
        assert not snapshot["synthetic"] and not snapshot["allow_reconciliation"]
        assert all(
            f["occupancy"] is None for f in snapshot["cameras"]["door"]["frames"]
        )


def test_restart_reads_committed_rows_and_distinguishes_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(live, "OUT", tmp_path)
    clock = live.Clock()
    for run in ("first", "next"):
        done = threading.Event()
        cam = live.Camera("door", config(), TEST_URL, lambda img: [], done, clock, run)
        cam.reader.offer(monotonic(), 0, image(1))

        def process():
            frame = cam.engine.step(0, [])
            cam.save(frame)
            cam.save(frame)
            cam.missing(1, "offline")

        cam.consume = process
        cam.run()
        assert not cam.error
    for run in ("first", "next"):
        with sqlite3.connect(tmp_path / f"{run}-door.sqlite") as db:
            rows = db.execute("SELECT frame,events FROM samples ORDER BY t").fetchall()
            assert len(rows) == 2
            assert json.loads(rows[1][0])["visible"] is None
            assert json.loads(rows[1][1])[0]["kind"] == "gap"
            assert TEST_URL not in str(rows)


def test_recovery_latency_is_not_source_downtime():
    timeline = [
        dict(t=t, kind=kind, camera="door")
        for t, kind in [
            (3, "stopped"),
            (3.5, "gap"),
            (13, "restored"),
            (14, "recovery"),
        ]
    ]
    cameras = {"queue": {"frames": [dict(t=t, state="online") for t in range(15)]}}
    assert live.summarize(timeline, cameras) == dict(
        offline_s=10.5, reconnect_s=1, detect_s=0.5, source_down_s=10, other_frames=10
    )


def test_reconciliation_preserves_raw_totals_and_expires_at_recovery(tmp_path):
    engine = Engine(config())
    engine.entries, engine.exits = 3, 2
    engine.occupancy = None
    frame = engine.step(1, [])
    name = "live-123456789abc"
    path = tmp_path / (name + "-door.reconcile")
    state = dict(
        mode="live",
        id=name,
        allow_reconciliation=True,
        cameras={
            "door": dict(state="online", config={"coverage": True}, frames=[frame])
        },
    )
    (tmp_path / "live.json").write_text(json.dumps(state))
    live.live_correction.request(tmp_path, "door", "7")
    with pytest.raises(ValueError):
        live.live_correction.request(tmp_path, "door", "8")
    live.live_correction.apply(path, engine, frame, monotonic())
    assert frame["occupancy"] == 7 and engine.events[-1]["kind"] == "correction"
    live.live_correction.request(tmp_path, "door", "8")
    engine.gap(2)
    engine.recover(3)
    after = engine.step(3, [])
    live.live_correction.apply(path, engine, after, monotonic())
    assert after["occupancy"] is None and engine.events[-1]["kind"] == "review"
    assert [after["entries"], after["exits"]] == [3, 2]
    assert not path.exists()


def test_checked_in_rtsp_trace_reconciles():
    from scripts.rtsp_report import read, verify, verify_inputs

    verify(read("results/live.json"), read("web/sample/live.json"))
    for identifier in ("single", "stuck", "4fps"):
        verify_inputs(read(f"results/live-{identifier}.json"))
