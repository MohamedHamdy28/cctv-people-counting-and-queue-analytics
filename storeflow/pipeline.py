"""Presentation-time decoding, annotation, and transactional run persistence."""

import csv
import json
import sqlite3
import time
from contextlib import closing, ExitStack
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

import av
import cv2
import numpy as np
import psutil

from .detector import Detector, info
from .engine import Config, Engine
from .guard import Evidence
from .lane import LaneMotion, assist

OUT = Path("outputs")
DB = OUT / "storeflow.sqlite"
MINT = (198, 235, 123)
NAVY = (39, 31, 8)
WHITE = (250, 250, 245)
SCHEMA = 1


def dump(path, data):
    tmp = path.with_suffix(".partial")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n"
    )
    tmp.replace(path)


def read(path):
    return json.loads(Path(path).read_text())


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(data, db=DB):
    """One transaction. A retry replaces the entire immutable time series atomically."""
    db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS runs (run TEXT PRIMARY KEY, metadata TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events (run TEXT, seq INTEGER, t REAL, kind TEXT, payload TEXT, PRIMARY KEY(run,seq));
        CREATE TABLE IF NOT EXISTS metrics (run TEXT, t REAL, payload TEXT, PRIMARY KEY(run,t));
        """)
        uid = data["id"]
        meta = {k: v for k, v in data.items() if k not in ("frames", "events")}
        con.execute("INSERT OR REPLACE INTO runs VALUES(?,?)", (uid, json.dumps(meta)))
        con.execute("DELETE FROM events WHERE run=?", (uid,))
        con.execute("DELETE FROM metrics WHERE run=?", (uid,))
        con.executemany(
            "INSERT INTO events VALUES(?,?,?,?,?)",
            (
                (uid, i, e["t"], e["kind"], json.dumps(e))
                for i, e in enumerate(data["events"])
            ),
        )
        con.executemany(
            "INSERT INTO metrics VALUES(?,?,?)",
            (
                (uid, f["t"], json.dumps({k: v for k, v in f.items() if k != "tracks"}))
                for f in data["frames"]
            ),
        )


def cell(s):
    if s is None:
        return "unknown"
    if isinstance(s, str) and s.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + s
    return s


def export(data, folder, stem=""):
    folder.mkdir(parents=True, exist_ok=True)
    for key, fields in (
        ("events", "t kind track epoch detail"),
        (
            "counts",
            "t entries exits visible occupancy queue peak peak_t above alert epoch state",
        ),
    ):
        with (folder / (stem + key + ".csv")).open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(
                ["run", "camera"] + fields.split() + ["zone", "quality", "evidence"]
            )
            for row in data["events" if key == "events" else "frames"]:
                kind = row.get("kind", "")
                area = (
                    "queue"
                    if kind in ("alert", "clear")
                    else "line"
                    if kind in ("entry", "exit")
                    or row.get("proposed")
                    or row.get("source") == "lane_review"
                    else "camera"
                )
                quality = (
                    "review"
                    if kind in ("gap", "review", "recovery")
                    or row.get("source") == "lane"
                    else "observed"
                )
                if key == "counts" and row["occupancy"] is None:
                    quality = "occupancy unknown"
                writer.writerow(
                    [data["id"], data["config"]["id"]]
                    + [cell(row[k]) for k in fields.split()]
                    + [area, quality, f"{data['video']}#t={row['t']:.3f}"]
                )
    dump(folder / (stem + "summary.json"), data["summary"])


def annotate(bgr, frame, cfg):
    im = bgr.copy()
    h, w = im.shape[:2]

    def xy(p):
        return round(p[0] * w), round(p[1] * h)

    occupied = []

    def text(label, p, fg=WHITE):
        size = max(0.46, w / 1750)
        tw, th = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, size, 1)[0]
        x, y = max(0, min(w - tw - 12, p[0])), max(th + 10, p[1])
        for offset in (0, -1, -2, -3, 1, 2, 3):
            bottom = y + offset * (th + 15)
            if bottom < th + 10 or bottom >= h:
                continue
            if all(
                right < x
                or x + tw + 12 < left
                or bottom + 2 < top
                or bottom - th - 9 > base
                for left, top, right, base in occupied
            ):
                y = bottom
                break
        occupied.append((x, y - th - 9, x + tw + 12, y + 2))
        cv2.rectangle(im, (x, y - th - 9), (x + tw + 12, y + 2), NAVY, -1)
        cv2.putText(im, label, (x + 6, y - 4), 0, size, fg, 1, cv2.LINE_AA)

    poly = np.array([xy(p) for p in cfg.zone], np.int32)
    mask = im.copy()
    cv2.fillPoly(mask, [poly], MINT)
    cv2.addWeighted(im, 0.9, mask, 0.1, 0, im)
    cv2.polylines(im, [poly], True, MINT, 2, cv2.LINE_AA)
    a, b = map(xy, cfg.line)
    if cfg.lane_height is not None:
        height = cfg.lane_height * h
        top = (a[1] + b[1]) / 2 - height
        for i in range(3):
            y = round(top + i * height / 3)
            cv2.line(im, (a[0], y), (b[0], y), (73, 184, 247), 2)
    cv2.line(im, a, b, NAVY, 5, cv2.LINE_AA)
    cv2.line(im, a, b, MINT, 3, cv2.LINE_AA)
    m = (np.array(a) + b) / 2
    n = np.array([a[1] - b[1], b[0] - a[0]])
    dst = tuple((m + n / np.linalg.norm(n) * w * 0.06).astype(int))
    cv2.arrowedLine(im, tuple(m.astype(int)), dst, MINT, 4, cv2.LINE_AA, tipLength=0.32)
    text("IN", dst, MINT)
    for tr in frame["tracks"]:
        box = tr["box"]
        p = xy(box[:2])
        cv2.rectangle(im, p, xy(box[2:]), NAVY, 4)
        cv2.rectangle(im, p, xy(box[2:]), MINT, 2)
        cv2.circle(
            im,
            xy(((box[0] + box[2]) / 2, box[1] + cfg.anchor * (box[3] - box[1]))),
            5,
            MINT,
            -1,
        )
    for tr in frame["tracks"]:
        text(f"#{tr['id']}  {tr['score']:.0%}", xy(tr["box"][:2]), MINT)
    text(
        f"{frame['t']:05.1f}s    IN {frame['entries']}    OUT {frame['exits']}    ZONE {frame['queue']}"
        + ("   ALERT" if frame["alert"] else ""),
        (12, 37),
    )
    return im


class Video:
    def __init__(self, stack, path, w, h, fps):
        self.out = stack.enter_context(
            av.open(str(path), "w", options={"movflags": "+faststart"})
        )
        self.stream = self.out.add_stream(
            "libx264", rate=Fraction(fps).limit_denominator(1001)
        )
        self.stream.width, self.stream.height = w, h
        self.stream.pix_fmt = "yuv420p"
        self.stream.options = {
            "preset": "veryfast",
            "crf": "19",
            "threads": "1",
            "g": str(max(1, round(fps))),
        }
        self.stream.codec_context.time_base = Fraction(1, 90000)
        stack.callback(self.flush)

    def push(self, t, im):
        f = av.VideoFrame.from_ndarray(im, format="bgr24")
        f.time_base = Fraction(1, 90000)
        f.pts = round(t * 90000)
        for packet in self.stream.encode(f):
            self.out.mux(packet)

    def flush(self):
        for packet in self.stream.encode():
            self.out.mux(packet)


def frames(source):
    """Limit untrusted local recordings to MP4, a single local file and ten minutes."""
    if (
        source.suffix.lower() != ".mp4"
        or not 0 < source.stat().st_size <= 512 * 1024 * 1024
    ):
        raise ValueError("Use a nonempty MP4 of at most 512 MiB.")
    with av.open(
        str(source),
        format="mov",
        options={"protocol_whitelist": "file", "enable_drefs": "0"},
    ) as movie:
        if not movie.streams.video:
            raise ValueError("No video track.")
        stream = movie.streams.video[0]
        if stream.width * stream.height > 3840 * 2160:
            raise ValueError("Maximum source size is 4K.")
        fps = float(stream.average_rate or 25)
        duration = float(stream.duration * stream.time_base) if stream.duration else 0.0
        if duration > 600.1:
            raise ValueError("Maximum duration is ten minutes.")
        start = last = None
        for i, f in enumerate(movie.decode(stream)):
            if f.pts is None:
                raise ValueError("Missing video timestamps.")
            if start is None:
                start = f.time
            t = round(f.time - start, 6)
            if t >= 600.1 or i >= 36000:
                raise ValueError("Maximum 10 minutes or 36,000 frames.")
            if last is not None and t <= last:
                continue
            last = t
            ratio = min(1, 1280 / max(f.width, f.height))
            w, h = [max(2, int(v * ratio) // 2 * 2) for v in (f.width, f.height)]
            yield (
                t,
                f.reformat(width=w, height=h, format="bgr24").to_ndarray(),
                min(60, max(fps, 1)),
                duration,
            )
        if last is None:
            raise ValueError("No decodable frames.")


def summarize(uid, cfg, frameset, events, duration):
    intervals = []
    for e in events:
        if e["kind"] == "alert":
            intervals.append(dict(start=e["t"], end=None))
        if e["kind"] == "clear" and intervals:
            intervals[-1]["end"] = e["t"]
    end = frameset[-1]
    return dict(
        id=uid,
        camera=cfg.id,
        config_version=SCHEMA,
        config=cfg.model_dump(mode="json"),
        model=info(cfg.detail)[3] + " 0.1.1rc0",
        model_sha256=info(cfg.detail)[1],
        duration=duration,
        observed_s=end["t"],
        frames=len(frameset),
        alerts=intervals,
        reviews=sum(e["kind"] == "review" for e in events),
        **{
            k: end[k]
            for k in (
                "entries",
                "exits",
                "visible",
                "queue",
                "peak",
                "peak_t",
                "above",
                "occupancy",
            )
        },
    )


def replay(uid, cfg, rows, w, h, fps, duration, video, *, motion=None):
    if cfg.lane_height is not None and (not cfg.guard or fps < 4):
        raise ValueError("Lane assist requires Guard and at least 4 fps")
    evidence = Evidence() if cfg.guard else None
    # Resolve occupancy only once, after verifying the provisional events.
    provisional = (
        cfg.model_copy(update={"guard": False, "initial": None}) if cfg.guard else cfg
    )
    engine = Engine(provisional)
    history = []
    for t, dets in rows:
        if history and t - history[-1]["t"] > max(1.0, 3 / fps):
            engine.gap(history[-1]["t"] + 1 / fps)
            engine.recover(t)
        history.append(engine.step(t, dets))
        if evidence:
            evidence.collect(engine, t)
    if evidence:
        engine.events = evidence.resolve(cfg, history, engine.events)
    if cfg.lane_height is not None:
        added = assist(cfg, history, engine.events, motion)
    summary = summarize(uid, cfg, history, engine.events, duration)
    if cfg.lane_height is not None:
        summary["lane_estimates"] = added
        summary["lane_reviews"] = sum(
            e.get("source") == "lane_review" for e in engine.events
        )
    if evidence:
        summary["held"] = sum("proposed" in e for e in engine.events)
    gaps = [e["t"] for e in engine.events if e["kind"] == "gap"]
    ends = [e["t"] for e in engine.events if e["kind"] == "recovery"]
    summary["missing_s"] = round(sum(b - a for a, b in zip(gaps, ends)), 4)
    summary["observed_s"] = round(
        sum(
            f["t"] - p["t"]
            for p, f in zip(history, history[1:])
            if p["epoch"] == f["epoch"]
        ),
        4,
    )
    return dict(
        id=uid,
        name=cfg.name,
        synthetic=cfg.synthetic,
        video=video,
        duration=duration,
        width=w,
        height=h,
        fps=fps,
        config=cfg.model_dump(mode="json"),
        frames=history,
        events=engine.events,
        summary=summary,
    )


def analyze(source, cfg, uid=None, detector=None, reference=None):
    from .review import check
    from .report import report

    uid = uid or uuid4().hex[:16]
    folder = OUT / uid
    folder.mkdir(parents=True, exist_ok=True)

    def status(s, p, error=None):
        dump(folder / "status.json", {"status": s, "progress": p, "error": error})

    status("running", 0)
    try:
        start = utc()
        detector = detector or Detector(cfg)
        motion = LaneMotion(cfg) if cfg.lane_height is not None else None
        rows = []
        times = []
        rss = 0
        process = psutil.Process()
        with ExitStack() as stack:
            for t, im, fps, duration in frames(source):
                if not rows:
                    h, w = im.shape[:2]
                    video = Video(stack, folder / "video.mp4", w, h, fps)
                then = time.perf_counter()
                if motion is not None:
                    if fps < 4:
                        raise ValueError("Lane assist needs at least 4 fps")
                    motion.add(t, im)
                rows.append((t, detector(im)))
                times.append(1000 * (time.perf_counter() - then))
                rss = max(rss, process.memory_info().rss)
                video.push(t, im)
                if len(rows) % 5 == 0:
                    status("running", min(89, int(t * 90 / (duration or 600))))
        duration = round(max(duration, rows[-1][0] + 1 / fps), 6)
        data = replay(
            uid,
            cfg,
            rows,
            w,
            h,
            fps,
            duration,
            f"/api/v1/runs/{uid}/files/video.mp4",
            motion=motion,
        )
        with ExitStack() as stack:
            annotated = Video(stack, folder / "annotated.mp4", w, h, fps)
            for (t, im, *_), row in zip(frames(source), data["frames"], strict=True):
                annotated.push(t, annotate(im, row, cfg))
        data["summary"].update(
            started=start,
            completed=utc(),
            inference_ms_p50=float(np.median(times)),
            inference_ms_p95=float(np.percentile(times, 95)),
            peak_inference_rss=rss,
        )
        check(data, folder, reference)
        export(data, folder)
        dump(folder / "replay.json", data)
        report(data, source, folder / "report.html")
        save(data)
        status("complete", 100)
        return data
    except Exception as exc:
        status(
            "error",
            0,
            str(exc)
            if isinstance(exc, ValueError) and type(exc).__module__ == "builtins"
            else "Unable to process video. Check file, model and disk space.",
        )
        raise


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("--config", type=Path, default=Path("configs/pilot.json"))
    p.add_argument("--reference", type=Path)
    p.add_argument(
        "--crowd", action="store_true", help="Use YOLOX-M and motion-gated tracklets"
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--guard",
        action="store_true",
        help="Review unstable line transitions in recorded video",
    )
    group.add_argument(
        "--steady",
        action="store_true",
        help="Also require stable passage on both sides",
    )
    a = p.parse_args()
    cfg = Config(**read(a.config))
    if a.steady and cfg.lane_height is not None:
        p.error("Lane assist needs Guard. Remove lane_height before choosing Steady.")
    if a.crowd or a.steady or a.guard:
        cfg = cfg.model_copy(
            update={
                "detail": True,
                "crowd": True,
                "steady": a.steady,
                "guard": a.guard or cfg.lane_height is not None,
            }
        )
    try:
        data = analyze(a.input, cfg, reference=a.reference)
        print(OUT / data["id"], json.dumps(data["summary"], indent=2))
    except Exception as e:
        raise SystemExit(f"Analysis failed: {e}")
