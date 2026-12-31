import csv
import io
from pathlib import Path

import av
from fastapi.testclient import TestClient
import numpy as np
import pytest

from storeflow import api, detector, pipeline
from storeflow.engine import Config
from storeflow.pipeline import read


def test_readback():
    with TestClient(api.app) as c:
        assert c.get("/api/v1/health").json()["status"] == "ok"
        assert "storeflow-api" in c.get("/").text
        assert c.get("/api/v1/comparison").json()["diff"] == {"iou": [0.45, 0.30]}
        for uid in ("door", "queue"):
            root = f"/api/v1/runs/{uid}"
            d = c.get(root + "/replay").json()
            csvdata = c.get(root + "/files/events.csv").text
            rows = list(csv.DictReader(io.StringIO(csvdata)))
            report = c.get(root + "/files/report.html").text
            summary = c.get(root + "/files/summary.json").json()
            metrics = c.get(root + "/metrics").json()
            assert d["summary"] == summary
            assert d["events"] == c.get(root + "/events").json()
            assert [e["kind"] for e in d["events"]] == [e["kind"] for e in rows]
            for kind, key in [("entry", "entries"), ("exit", "exits")]:
                n = sum(e["kind"] == kind for e in rows)
                assert n == metrics[-1][key] == summary[key]
                assert f"{key.title()}<strong>{n}</strong>" in report
            assert c.get(root + "/files/source.mp4").status_code == 404


def test_refuse_inputs():
    with TestClient(api.app) as c:
        assert (
            c.post("/api/v1/config", json={"url": "http://example.invalid"}).status_code
            == 422
        )
        cfg = Path("configs/door.json").read_text()
        for name, content in [
            ("a.mp4", b""),
            ("../a.mp4", b"0000ftyp0000"),
            ("clip.mkv", b"a"),
            ("a.mp4", b"text"),
        ]:
            r = c.post(
                "/api/v1/runs", files={"file": (name, content)}, data={"config": cfg}
            )
            assert r.status_code == 415
        assert (
            c.post(
                "/api/v1/config", json={}, headers={"Origin": "https://example.invalid"}
            ).status_code
            == 403
        )


def test_missing_model(monkeypatch, tmp_path):
    monkeypatch.setattr(detector, "MODEL", tmp_path / "missing")
    with pytest.raises(ValueError, match="make model"):
        detector.Detector(Config(**read("configs/door.json")))


def test_empty_scene(tmp_path):
    path = tmp_path / "empty.mp4"
    from contextlib import ExitStack

    with ExitStack() as stack:
        v = pipeline.Video(stack, path, 160, 90, 10)
        for t in (0, 0.1, 0.21, 0.46):
            v.push(t, np.zeros((90, 160, 3), np.uint8))
    assert [round(t, 2) for t, *_ in pipeline.frames(path)] == [0, 0.1, 0.21, 0.46]
    data = pipeline.analyze(
        path, Config(**read("configs/pilot.json")), detector=lambda im: []
    )
    assert data["events"] == [] and data["summary"]["visible"] == 0


@pytest.mark.skipif(not detector.ready(), reason="make model for inference integration")
def test_real_upload_restart():
    with TestClient(api.app) as c:
        change = Path("configs/door.json").read_text()
        with open("web/sample/door.mp4", "rb") as src:
            r = c.post(
                "/api/v1/runs",
                files={"file": ("door.mp4", src)},
                data={"config": change},
            )
        assert r.status_code == 202
        uid = r.json()["id"]
    with TestClient(api.app) as c:
        root = "/api/v1/runs/" + uid
        assert c.get(root).json()["status"] == "complete"
        d = c.get(root + "/replay").json()
        assert d["events"] == read("web/sample/door.json")["events"]
        assert (
            c.get(root + "/files/summary.json").json()["entries"]
            == d["summary"]["entries"]
        )
        assert (
            f"Entries<strong>{d['summary']['entries']}</strong>"
            in c.get(root + "/files/report.html").text
        )
        assert (
            c.get(root + "/files/events.csv").text.count(",entry,")
            == d["summary"]["entries"]
        )
        assert len(c.get(root + "/metrics").json()) == len(d["frames"])
        assert (
            c.get(
                root + "/files/video.mp4", headers={"Range": "bytes=0-100"}
            ).status_code
            == 206
        )
        for f in ("annotated.mp4", "video.mp4"):
            with av.open(str(pipeline.OUT / uid / f)) as v:
                assert len(list(v.decode(video=0))) == len(d["frames"])
