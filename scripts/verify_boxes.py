"""Restrict the review archive to numeric public fixture measurements."""

from pathlib import Path
import hashlib
import json
import sys
import math
import re

GROUPS = {
    "validation": ["lobby", "register"],
    "original": ["door", "queue", "normal", "dim", "stress", "later"],
    "supermarket": ["entrance", "entrance2", "checkout", "lane", "exit"],
}
MODELS = (
    "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
    "21ff6cfdeb53b013bac2249599e55f00bff3cfdfdab37ed7a4620818c1d15b3f",
)


def check(name, model, root=None):
    folder = (
        "web/sample"
        if name in {"door", "queue", "entrance", "checkout", "carts"}
        else "fixtures"
    )
    digest = hashlib.sha256(Path(folder, name + ".mp4").read_bytes()).hexdigest()
    root = root or Path("boxes", "detections-" + name)
    path = root / f"v11-{digest}-{model}-0.08.json"
    if not __debug__ or path.is_symlink():
        raise ValueError("Verification requires enabled assertions and regular files")
    obj = json.loads(path.read_text())
    assert set(obj) == {"sha256", "model_sha256", "timing", "artifact"}
    assert obj["sha256"] == digest and obj["model_sha256"] == model
    media = obj["artifact"]
    assert set(media) == {"w", "h", "duration", "fps", "rows"}
    rows = media["rows"]
    fps = {"carts": 6, "high": 5, "forecourt": 6}.get(name, 10)
    assert (media["w"], media["h"], media["fps"], media["duration"]) == (
        960,
        540,
        fps,
        len(rows) / fps,
    )
    timing = obj["timing"]
    assert set(timing) == {
        "cpu",
        "elapsed",
        "frames",
        "rss_bytes",
        "fps",
        "p50_ms",
        "p95_ms",
    }
    assert re.fullmatch(r"[A-Za-z0-9 .@()_-]{1,120}", timing["cpu"])
    assert all(math.isfinite(v) for k, v in timing.items() if k != "cpu")
    assert timing["frames"] == len(rows)
    for i, (t, dets) in enumerate(rows):
        assert t == round(i / fps, 6) and isinstance(dets, list)
        for d in dets:
            assert isinstance(d, list) and len(d) == 5 and all(0 <= v <= 1 for v in d)
    print(name, model[:8], len(rows))
    return path


if __name__ == "__main__":
    expected = {check(n, m) for n in GROUPS[sys.argv[1]] for m in MODELS}
    assert expected == set(Path("boxes").glob("detections-*/v11-*.json"))
