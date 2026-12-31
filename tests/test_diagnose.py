"""Lightweight controlled tests. The optional model test uses the full demo clip."""

from contextlib import ExitStack
from pathlib import Path

import av
import numpy as np
import pytest

from storeflow import diagnose
from storeflow.detector import ready
from storeflow.pipeline import Video, dump, read

CONFIG = Path("configs/door.json")


def test_scoring_distinguishes_no_labels_from_no_crossings():
    entry = {"kind": "entry", "t": 0.5}
    assert diagnose.score([entry], None)["metrics"] is None
    negative = diagnose.score([entry], [])["metrics"]
    assert negative["false"] == 1 and negative["recall"] is None
    pair = diagnose.score([entry, entry, {"kind": "review", "t": 0.6}], [entry])[
        "metrics"
    ]
    assert (pair["tp"], pair["duplicates"], pair["false"]) == (1, 1, 0)


def test_reject_equal_and_invalid_settings():
    for value in (0.30, 0, 1.1):
        with pytest.raises(ValueError):
            diagnose.diagnose(Path("missing.mp4"), CONFIG, baseline=value)


def test_reject_overlong_before_inference(monkeypatch):
    monkeypatch.setattr(diagnose, "frames", lambda _: iter([(0, None, 10, 180.01)]))
    with pytest.raises(ValueError, match="three minutes"):
        diagnose.diagnose(Path("overlong.mp4"), CONFIG)


def test_shared_detection_schedule_and_synchronized_output(monkeypatch, tmp_path):
    monkeypatch.setattr(diagnose, "OUT", tmp_path)
    calls = []

    def detector(cfg):
        def detect(frame):
            calls.append(frame.shape)
            return []

        return detect

    monkeypatch.setattr(diagnose, "Detector", detector)
    clip = tmp_path / "short.mp4"
    times = [0, 0.1, 0.35, 0.45]
    with ExitStack() as stack:
        video = Video(stack, clip, 320, 180, 10)
        for t in times:
            video.push(t, np.zeros((180, 320, 3), dtype=np.uint8))
    labels = tmp_path / "labels.json"
    dump(labels, {"crossings": [{"kind": "entry", "t": 0.2}]})
    folder = diagnose.diagnose(clip, CONFIG, reference=labels)
    assert len(calls) == len(times)
    report = read(folder / "diagnosis.json")
    assert report["scored"] and report["frames"] == len(times)
    assert report["results"]["baseline"]["metrics"]["missed"] == 1
    assert report["results"]["adjusted"]["predicted"] == {"entry": 0, "exit": 0}
    before, after = read(folder / "baseline.json"), read(folder / "adjusted.json")
    assert read(folder / "diff.json") == {"iou": [0.45, 0.30]}
    assert {**before, "iou": 0.30} == after
    with av.open(str(folder / "comparison.mp4")) as output:
        assert output.streams.video[0].codec_context.name == "h264"
        assert not output.streams.audio
        assert [f.time for f in output.decode(video=0)] == pytest.approx(
            times, abs=0.001
        )
    dump(labels, {"camera": "elsewhere", "crossings": []})
    with pytest.raises(ValueError, match="camera"):
        diagnose.diagnose(clip, CONFIG, reference=labels)


@pytest.mark.skipif(not ready(), reason="Requires verified local model")
def test_actual_diagnosis(monkeypatch, tmp_path):
    monkeypatch.setattr(diagnose, "OUT", tmp_path)
    directory = diagnose.diagnose(
        Path("web/sample/door.mp4"), CONFIG, reference=Path("fixtures/door.json")
    )
    report = read(directory / "diagnosis.json")
    for key, filename in [("baseline", "baseline"), ("adjusted", "door")]:
        measured = report["results"][key]
        released = read(Path(f"web/sample/{filename}.json"))
        assert measured["events"] == released["events"]
        assert (
            measured["metrics"]["missed"] == released["summary"]["comparison"]["missed"]
        )
