import json
from pathlib import Path

import numpy as np
import pytest

from storeflow import verify_recording as checker


@pytest.fixture
def recording(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = dict(
        id="private_site",
        name="Private camera",
        line=[[0.1, 0.65], [0.9, 0.65]],
        zone=[[0.1, 0.2], [0.9, 0.2], [0.9, 0.9], [0.1, 0.9]],
        steady=True,
    )
    Path("config.json").write_text(json.dumps(config))
    ref = dict(
        camera=config["id"],
        line=config["line"],
        zone=config["zone"],
        crossings=[],
        queue=[{"t": 0, "count": 0}],
    )

    def decode(path):
        assert path == tmp_path / "private.mp4"
        for i in range(10):
            yield i / 10, np.zeros((2, 4, 3), np.uint8), 10, 1.0
        # Verify the label file is not required before the last frame.
        Path("labels.json").write_text(json.dumps(ref))

    monkeypatch.setattr(checker, "frames", decode)
    return ref


def test_one_detector_pass_and_no_customer_artifacts(recording, monkeypatch, capsys):
    calls = []

    def build(cfg):
        assert cfg.detail and cfg.crowd and not cfg.steady and not cfg.guard
        assert not calls

        def detect(image):
            calls.append(1)
            return [(0.25, 0.15, 0.45, 0.5 if len(calls) <= 4 else 0.83, 0.91)]

        return detect

    monkeypatch.setattr(checker, "Detector", build)
    checker.main(
        ["private.mp4", "--config", "config.json", "--reference", "labels.json"]
    )
    output = capsys.readouterr().out
    scores = json.loads(output)
    assert len(calls) == 10 and "private" not in output.lower()
    assert scores["crowd"]["false"] == 1 and scores["crowd"]["held"] == 0
    assert scores["guard"]["false"] == 0 and scores["guard"]["held"] == 1
    for metrics in scores.values():
        assert metrics["samples"] == 1
        assert all(v is None or type(v) in (int, float) for v in metrics.values())
    assert {p.name for p in Path.cwd().iterdir()} == {"config.json", "labels.json"}


@pytest.mark.parametrize("key", ["camera", "line", "zone"])
def test_require_identical_calibration(recording, key):
    recording[key] = "other" if key == "camera" else recording[key][::-1]
    with pytest.raises(ValueError, match="must match"):
        checker.verify("private.mp4", "config.json", "labels.json", lambda _: [])


def test_reference_passage_must_be_in_clip(recording):
    recording["crossings"] = [dict(kind="entry", t=1.5)]
    with pytest.raises(ValueError, match="inside the recording"):
        checker.verify("private.mp4", "config.json", "labels.json", lambda _: [])


def test_gate_visibility_uses_direction_bounds_and_distinct_frames():
    from storeflow.review import Passage

    cfg = checker.Config(
        id="gate",
        name="Gate",
        line=((0.1, 0.65), (0.9, 0.65)),
        zone=[(0.1, 0.1), (0.9, 0.1), (0.9, 0.9)],
    )
    enter = Passage(t=1, kind="entry")
    leave = Passage(t=1, kind="exit")
    before = (0.3, 0.2, 0.4, 0.5, cfg.low)
    after = (0.3, 0.2, 0.4, 0.8, cfg.low)
    outside = (0.92, 0.2, 0.99, 0.8, cfg.low)
    rows = [(0, [before]), (2, [after])]
    check = checker.unsupported_windows
    assert check(cfg, rows, [enter]) == 0
    assert check(cfg, rows, [leave]) == 1
    assert check(cfg, [(1, [before, after])], [enter]) == 1
    assert check(cfg, [(0, [before]), (1, [outside]), (2.1, [after])], [enter]) == 1
    assert check(cfg, [(0, [before]), (2, [(*after[:4], 0.01)])], [enter]) == 1
    assert check(cfg, [], []) == 0


def test_cctv_aggregates_are_balanced_and_contain_no_media_or_event_logs():
    results = json.loads(Path("results/guard/local.json").read_text())
    assert set(results) == {"grocery", "busy", "shop"}
    for pair in results.values():
        crowd, guard = pair["crowd"], pair["guard"]
        assert crowd["entries"] + crowd["exits"] == (
            guard["entries"] + guard["exits"] + guard["held"]
        )
        for name in (
            "ref_entries",
            "ref_exits",
            "queue_abs",
            "samples",
            "unsupported_windows",
            "peak",
            "alerts",
        ):
            assert crowd[name] == guard[name]
        for m in pair.values():
            assert all(v is None or type(v) in (int, float) for v in m.values())
            assert m["tp"] + m["missed"] == m["ref_entries"] + m["ref_exits"]
            assert m["tp"] + m["false"] + m["duplicates"] == m["entries"] + m["exits"]
            assert m["mae"] == m["queue_abs"] / m["samples"]
            assert 0 <= m["unsupported_windows"] <= m["tp"] + m["missed"]
