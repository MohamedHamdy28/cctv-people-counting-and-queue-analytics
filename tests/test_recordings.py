"""The read-only demo and measurements must stay tied to the published recordings."""

from hashlib import sha256

import av
import pytest

from storeflow.evaluate import DEV, TEST, TEMPORAL, aggregate, measure, source
from storeflow.pipeline import read


@pytest.mark.parametrize("name", DEV + TEST + TEMPORAL)
def test_recording_evidence(name):
    video = source(name)
    digest = sha256(video.read_bytes()).hexdigest()
    ref = read(f"fixtures/{name}.json")
    assert ref["source"] == "ai-assisted"
    with av.open(str(video)) as media:
        (stream,) = media.streams
        assert stream.type == "video" and stream.codec_context.name == "h264"
        assert (stream.width, stream.height) == (960, 540)
        assert stream.average_rate == 10
        assert stream.frames == len(ref["queue"]) * 10

    runs = [read(f"results/{name}-{v}.json") for v in ("baseline", "adjusted")]
    before, after = [r["config"] for r in runs]
    assert {**before, "iou": 0.30} == after
    assert before["iou"] == 0.45
    assert before["line"] == ref["line"] and before["zone"] == ref["zone"]
    assert not before["synthetic"] and not before["coverage"]
    assert before["initial"] is None
    for run in runs:
        assert run["sha256"] == digest
        assert run["metrics"]["samples"] == len(ref["queue"])
    if name in DEV:
        replay = read(f"web/sample/{name}.json")
        assert replay["config"] == after
        assert replay["events"] == runs[1]["events"]
        assert measure(replay, ref) == runs[1]["metrics"]
    if name in TEMPORAL:
        original = read("configs/door.json")
        assert after == {**original, "name": after["name"], "id": name}


def test_reported_split_and_directional_counts():
    scores = read("results/scores.json")
    for setting in ("baseline", "adjusted"):
        pooled = aggregate([scores[n][setting] for n in TEST])
        assert pooled == scores["held-out"][setting]
        assert pooled["ref_entries"] + pooled["ref_exits"] == 20
        assert pooled["samples"] == 75
    pair = read("web/sample/comparison.json")
    assert (pair["expected"], pair["baseline"], pair["adjusted"]) == (2, 1, 2)
