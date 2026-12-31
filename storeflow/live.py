"""Two-camera, local-only monitoring and reproducible fault injection."""

import argparse
from collections import deque
from contextlib import ExitStack, closing
from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import platform
import signal
import sqlite3
import threading
from time import monotonic
import uuid

import av
import cv2
import numpy as np
import onnxruntime
import psutil

from .engine import Config, Engine
from .detector import Detector, SHA256
from . import live_correction
from .live_reader import Reader, STALE_S
from .live_sim import Simulator, STREAM_FPS, VERSION


OUT = Path("outputs")
SAMPLE = Path("web/sample")
WARMUP = 3


def atomic(path, data):
    part = path.with_suffix(path.suffix + ".part")
    part.write_bytes(data)
    part.replace(path)


def dump(path, obj):
    atomic(path, json.dumps(obj, separators=(",", ":"), allow_nan=False).encode())


def jpeg(image):
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tobytes()


class Clock:
    def __init__(self):
        self.origin = monotonic()
        self.started = datetime.now(timezone.utc)

    def elapsed(self, stamp=None):
        return round((monotonic() if stamp is None else stamp) - self.origin, 6)

    def utc(self, t):
        return (
            (self.started + timedelta(seconds=t))
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )


class Camera:
    """One bounded reader, one dedicated inference consumer, one SQLite writer."""

    def __init__(
        self, name, config, url, detector, done, clock, run, capture_start=None
    ):
        self.name, self.cfg = name, config
        self.detector, self.engine = detector, Engine(config)
        self.clock, self.done = clock, done
        self.reader = Reader(url, done)
        self.dimensions = None
        self.database = OUT / f"{run}-{name}.sqlite"
        self.correction_path = self.database.with_suffix(".reconcile")
        self.can_correct = False
        self.frames = deque(maxlen=4800)
        self.events = deque(maxlen=2048)
        self.state = "reconnecting"
        self.connection = self.processed = 0
        self.lock = threading.Lock()
        self.capture_start = capture_start
        self.sprites = []
        self.sprite = (
            np.zeros((1350, 2400, 3), np.uint8) if capture_start is not None else None
        )
        self.error = False
        self.last_image = -1.0

    def snapshot(self):
        with self.lock:
            return dict(
                name=self.cfg.name,
                config=self.cfg.model_dump(),
                state=self.state,
                frames=list(self.frames),
                events=list(self.events),
                processed=self.processed,
                dropped=self.reader.dropped,
            )

    def save(self, frame):
        t = frame["t"]
        frame.update(
            utc=self.clock.utc(t), processed=self.processed, dropped=self.reader.dropped
        )
        batch = [dict(e, utc=self.clock.utc(e["t"])) for e in self.engine.events]
        self.engine.events.clear()
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO samples VALUES(?, ?, ?)",
                (t, json.dumps(frame), json.dumps(batch)),
            )
        with self.lock:
            self.state = frame["state"]
            self.frames.append(frame)
            self.events.extend(batch)
            for buffer in (self.frames, self.events):
                while buffer and t - buffer[0]["t"] > 130:
                    buffer.popleft()

    def missing(self, t, state):
        if state == self.state:
            return
        e = self.engine
        if self.connection or state != "reconnecting":
            e.gap(t)
        self.save(
            dict(
                t=t,
                tracks=[],
                entries=e.entries,
                exits=e.exits,
                visible=None,
                queue=None,
                occupancy=None,
                peak=e.peak,
                peak_t=e.peak_t,
                above=e.above,
                alert=False,
                state=state,
                epoch=e.epoch,
            )
        )
        (OUT / f"{self.name}.jpg").unlink(missing_ok=True)

    def evidence(self, image, t):
        if t - self.last_image >= 0.18:
            atomic(OUT / f"{self.name}.jpg", jpeg(image))
            self.last_image = t
        if self.capture_start is None:
            return
        cell = int(t - self.capture_start)
        if 0 <= t - self.capture_start < 25 and (
            not self.sprites or self.sprites[-1]["cell"] != cell
        ):
            row, col = divmod(cell, 5)
            self.sprite[row * 270 : (row + 1) * 270, col * 480 : (col + 1) * 480] = (
                cv2.resize(image, (480, 270))
            )
            self.sprites.append({"cell": cell, "t": t})

    def consume(self):
        e = self.engine
        while not self.done.is_set():
            frame, state, stamp = self.reader.take()
            if self.done.is_set():
                return
            if frame is None:
                if state != "online":
                    self.missing(self.clock.elapsed(stamp), state)
                continue
            t = self.clock.elapsed(frame.t)
            if e.last is not None and (
                t - e.last > 2.0 or self.connection != frame.connection
            ):
                self.missing(min(e.last + STALE_S, t - 0.000001), "stale")
            self.connection = frame.connection
            self.dimensions = list(frame.image.shape[:2][::-1])
            start = monotonic()
            boxes = self.detector(frame.image)
            inferred = monotonic()
            e.recover(t)
            data = e.step(t, boxes)
            ready = monotonic()
            if self.can_correct:
                live_correction.apply(self.correction_path, e, data, frame.t)
            self.processed += 1
            data.update(
                inference_ms=round((inferred - start) * 1000, 3),
                processing_ms=round((ready - start) * 1000, 3),
                decoded_to_result_ms=round((ready - frame.t) * 1000, 3),
            )
            self.save(data)
            self.evidence(frame.image, t)

    def run(self):
        try:
            with closing(sqlite3.connect(self.database)) as db:
                self.db = db
                db.execute(
                    "CREATE TABLE samples(t REAL PRIMARY KEY, frame TEXT, events TEXT)"
                )
                db.execute(
                    "CREATE TABLE metadata(run_start_utc TEXT, config TEXT, model_sha256 TEXT)"
                )
                with db:
                    db.execute(
                        "INSERT INTO metadata VALUES(?, ?, ?)",
                        (self.clock.utc(0), self.cfg.model_dump_json(), SHA256),
                    )
                self.consume()
        except Exception:
            self.error = True
            self.done.set()

    def metrics(self, seconds):
        with closing(sqlite3.connect(self.database)) as db:
            rows = [
                json.loads(raw)
                for (raw,) in db.execute("SELECT frame FROM samples ORDER BY t")
            ]
        timings = {}
        for field in ("inference_ms", "processing_ms", "decoded_to_result_ms"):
            values = [f[field] for f in rows if field in f]
            timings[field] = {
                f"p{p}": round(float(np.percentile(values, p)), 3) if values else None
                for p in (50, 95)
            }
        r = self.reader
        return dict(
            processed=self.processed,
            decoded=r.decoded,
            dropped=r.dropped,
            duplicate_drops=r.duplicates,
            pending=r.decoded - r.dropped - self.processed,
            fps=round(self.processed / seconds, 3),
            connections=r.connections,
            frame_size=self.dimensions,
            **timings,
        )


def summarize(timeline, cameras):
    transitions = {}
    for event in timeline:
        if event["camera"] != "door":
            continue
        kind = event["kind"]
        if kind == "stopped" or (kind == "gap" and "stopped" not in transitions):
            transitions.clear()
        transitions.setdefault(kind, event["t"])
    result = dict(
        offline_s=None, source_down_s=None, reconnect_s=None, other_frames=None
    )
    for key, a, b in [
        ("offline_s", "gap", "recovery"),
        ("source_down_s", "stopped", "restored"),
        ("reconnect_s", "restored", "recovery"),
        ("detect_s", "stopped", "gap"),
    ]:
        if a in transitions and b in transitions and transitions[b] > transitions[a]:
            result[key] = round(transitions[b] - transitions[a], 6)
    if result["source_down_s"] is not None and "queue" in cameras:
        result["other_frames"] = sum(
            transitions["stopped"] <= f["t"] < transitions["restored"]
            and f["state"] == "online"
            for f in cameras["queue"]["frames"]
        )
    return result


def snapshot(run, cams, clock, notices, demo, mode, duration):
    cameras = {name: cam.snapshot() for name, cam in cams.items()}
    timeline = list(notices)
    for name, cam in cameras.items():
        timeline.extend(
            dict(e, camera=name)
            for e in cam["events"]
            if e["kind"] in {"gap", "recovery"}
        )
    timeline.sort(key=lambda e: e["t"])
    return dict(
        id=run,
        name="RTSP recovery drill" if demo else "RTSP monitor",
        started_utc=clock.utc(0),
        updated_utc=clock.utc(duration),
        duration=duration,
        synthetic=any(cam.cfg.synthetic for cam in cams.values()),
        source="loopback-recordings" if demo else "camera",
        mode=mode,
        allow_reconciliation=mode == "live"
        and any(cam.can_correct and cam.cfg.coverage for cam in cams.values()),
        cameras=cameras,
        timeline=timeline,
        summary=summarize(timeline, cameras),
    )


def resources(cams, sim):
    process = psutil.Process()
    rss = process.memory_info().rss
    for child in process.children():
        try:
            rss += child.memory_info().rss
        except psutil.NoSuchProcess:
            pass
    files = (
        [OUT / "live.json"]
        + [OUT / f"{n}.jpg" for n in cams]
        + [c.database for c in cams.values()]
    )
    if sim:
        files.extend(sim.files.values())
    size = 0
    for path in files:
        try:
            size += path.stat().st_size
        except FileNotFoundError:
            pass
    return rss, size


def benchmark(args, cams, data, sim, peak):
    cpu = platform.processor() or platform.machine()
    if Path("/proc/cpuinfo").exists():
        cpu = next(
            (
                line.split(":")[-1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
            cpu,
        )
    metrics = {name: c.metrics(data["duration"]) for name, c in cams.items()}
    return dict(
        id=data["id"],
        started_utc=data["started_utc"],
        duration=data["duration"],
        cpu=cpu,
        cpu_quota=Path("/sys/fs/cgroup/cpu.max").read_text().strip()
        if Path("/sys/fs/cgroup/cpu.max").exists()
        else None,
        model="YOLOX-Tiny",
        backend=f"ONNX Runtime {onnxruntime.__version__} CPU",
        model_sha256=SHA256,
        input_size=416,
        resize_long_side=cams["door"].cfg.scale,
        warmup_calls=WARMUP,
        simulator=VERSION if sim else None,
        source_fps=sim.fps if sim else None,
        source=data["source"],
        recording_sha256=sim.hashes if sim else None,
        stretch=sim.stretch if sim else None,
        synthetic=data["synthetic"],
        fault="stuck" if args.stuck else "stop" if args.failure else None,
        peak_rss_mib=round(peak[0] / 2**20, 2),
        peak_disk_mib=round(peak[1] / 2**20, 2),
        cameras=metrics,
        timeline=data["timeline"],
        summary=data["summary"],
    )


def run(args, stack, done):
    names = ["door"] if args.single else ["door", "queue"]
    configs = {
        n: Config.model_validate_json((args.config_dir / f"{n}.json").read_text())
        for n in names
    }
    if len({(c.scale, c.low) for c in configs.values()}) != 1:
        raise ValueError("The shared detector requires matching scale and low settings")
    for n, c in configs.items():
        if c.detail or c.crowd or c.steady or c.guard:
            raise ValueError("Crowd analysis options require recorded input")
        if c.id != n:
            raise ValueError("Camera id must match its configuration filename")
        if c.synthetic:
            raise ValueError(
                "Use the real recording or site configuration with synthetic=false"
            )
        (OUT / f"{n}.jpg").unlink(missing_ok=True)

    detector = Detector(configs["door"])
    for _ in range(WARMUP):
        detector(np.zeros((540, 960, 3), np.uint8))
    sim = None
    if args.demo:
        print(
            "Preparing recorded footage for forward RTSP playback...",
            flush=True,
        )
        sim = Simulator(stack, names, args.duration, fps=args.demo_fps)
        sim.start()
        urls = sim.urls
    else:
        urls = {n: os.getenv(f"STOREFLOW_{n.upper()}_RTSP", "") for n in names}

    cut = min(27, (args.duration - args.down) / 2)
    capture_start = cut - 5 if args.publish_sample and args.failure else None
    run_id = "live-" + uuid.uuid4().hex[:12]
    clock = Clock()
    cameras = {
        n: Camera(n, configs[n], urls[n], detector, done, clock, run_id, capture_start)
        for n in names
    }
    for camera in cameras.values():
        camera.can_correct = not args.publish_sample
    notices = []

    def notify(t, kind, detail):
        at = clock.elapsed(t)
        notices.append(
            dict(t=at, kind=kind, camera="door", detail=detail, utc=clock.utc(at))
        )

    tasks = [
        threading.Thread(target=f, daemon=True)
        for c in cameras.values()
        for f in (c.reader.run, c.run)
    ]
    if args.failure or args.stuck:
        tasks.append(
            threading.Thread(
                target=sim.interrupt,
                daemon=True,
                args=(clock.origin + cut, args.down, args.stuck, done, notify),
            )
        )
    for task in tasks:
        task.start()
    peak = [0, 0]
    try:
        while (
            clock.elapsed() < args.duration
            and not done.is_set()
            and not (OUT / "live.stop").exists()
        ):
            t = clock.elapsed()
            view = snapshot(run_id, cameras, clock, notices, args.demo, "live", t)
            dump(OUT / "live.json", view)
            peak = list(map(max, peak, resources(cameras, sim)))
            if int(t * 2) % 10 == 0:
                print(
                    f"{t:6.1f}s  "
                    + "  ".join(
                        f"{n}: {c.state}, {c.processed} frames"
                        for n, c in cameras.items()
                    ),
                    flush=True,
                )
            done.wait(max(0, min(0.5, args.duration - clock.elapsed())))
    finally:
        elapsed = clock.elapsed()
        done.set()
        for task in tasks:
            task.join(timeout=3)
    if any(c.error for c in cameras.values()):
        raise RuntimeError(
            "Live processing failed. Check disk space, configuration and decoder"
        )
    data = snapshot(run_id, cameras, clock, notices, args.demo, "ended", elapsed)
    ended = dict(
        data,
        cameras={name: dict(c, state="ended") for name, c in data["cameras"].items()},
    )
    dump(OUT / "live.json", ended)
    if not args.demo:
        for name in names:
            (OUT / f"{name}.jpg").unlink(missing_ok=True)
    results = benchmark(args, cameras, data, sim, peak)
    dump(OUT / f"{run_id}.json", results)
    print(json.dumps(results, indent=2), flush=True)
    if elapsed + 0.1 < args.duration:
        return
    if args.demo and not all(c.processed for c in cameras.values()):
        raise RuntimeError("Missing camera data")
    if args.failure or args.stuck:
        summary = data["summary"]
        if (
            not summary["other_frames"]
            or summary["reconnect_s"] is None
            or [e["kind"] for e in data["timeline"]]
            != ["stopped", "gap", "restored", "recovery"]
        ):
            raise RuntimeError("Recovery drill failed. Inspect outputs/live.json")
    if args.publish_sample:
        if args.failure:
            for name, c in cameras.items():
                atomic(SAMPLE / f"live-{name}.jpg", jpeg(c.sprite))
                data["cameras"][name].update(
                    sprite=f"sample/live-{name}.jpg", sprites=c.sprites
                )
            data["mode"] = "recorded"
            dump(SAMPLE / "live.json", data)
        identifier = (
            "live-single" if args.single else "live-stuck" if args.stuck else "live"
        )
        (Path("results") / f"{identifier}.json").write_text(
            json.dumps(results, indent=2) + "\n"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Publish the bundled recordings over local RTSP",
    )
    parser.add_argument("--single", action="store_true", help="Door only")
    parser.add_argument(
        "--demo-fps",
        type=int,
        choices=(3, 4),
        default=STREAM_FPS,
        help="Frames per second for each local recording, default 3",
    )
    parser.add_argument(
        "--publish-sample",
        action="store_true",
        help="Save simulator evidence in the project",
    )
    parser.add_argument("--config-dir", type=Path, default=Path("configs"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--failure", action="store_true")
    group.add_argument("--stuck", action="store_true")
    parser.add_argument("--duration", type=float, default=125)
    parser.add_argument("--down", type=float, default=10)
    parser.add_argument(
        "--reconcile",
        nargs=2,
        metavar=("CAMERA", "HEADCOUNT"),
        help="Submit a headcount to an active covered camera",
    )
    args = parser.parse_args()
    if args.reconcile:
        try:
            live_correction.request(OUT, *args.reconcile)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print("Headcount queued for the next frame. Check the correction event.")
        return
    if not 5 <= args.duration <= 3600:
        parser.error("Choose 5 to 3600 seconds")
    if args.failure or args.stuck:
        if not args.demo or args.single or not 2 <= args.down <= args.duration - 10:
            parser.error(
                "Faults need two demo cameras and at least 10 seconds outside the fault"
            )
    if args.publish_sample and (
        not args.demo
        or args.config_dir != Path("configs")
        or not (args.failure or args.single or args.stuck)
        or args.duration > 130
    ):
        parser.error(
            "Only publish a bundled failure, stall or single-camera drill up to 130 seconds"
        )
    cv2.setNumThreads(1)
    av.logging.set_level(av.logging.PANIC)
    OUT.mkdir(exist_ok=True)
    done = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: done.set())
    with ExitStack() as stack:
        lock = stack.enter_context((OUT / "live.lock").open("a"))
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("A monitor is already running here")
        (OUT / "live.stop").unlink(missing_ok=True)
        (OUT / "live.json").unlink(missing_ok=True)
        try:
            run(args, stack, done)
        except (ValueError, RuntimeError, OSError) as exc:
            raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
