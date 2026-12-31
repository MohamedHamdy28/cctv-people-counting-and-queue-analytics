"""Paired inference on real recordings. Each decoder pass uses source timestamps."""

import time
from hashlib import sha256
import platform
import cv2
import numpy as np
import psutil

from .detector import Detector, info
from .engine import Config
from .evaluate import source
from .pipeline import dump, frames, read, OUT


def detect(name, detail, fresh=False):
    cv2.setNumThreads(1)
    cfg = Config(**read("configs/door.json"), detail=detail)
    path = source(name)
    digest = sha256(path.read_bytes()).hexdigest()
    model = info(detail)[1]
    cache = OUT / f"v11-{digest}-{model}-{cfg.low}.json"
    if cache.exists() and not fresh:
        return read(cache)
    OUT.mkdir(exist_ok=True)
    det = Detector(cfg)
    proc = psutil.Process()
    start = time.perf_counter()
    rows = []
    latencies = []
    peak = 0
    for t, im, fps, duration in frames(path):
        then = time.perf_counter()
        rows.append((t, det(im)))
        latencies.append(1000 * (time.perf_counter() - then))
        peak = max(peak, proc.memory_info().rss)
        if len(rows) % 50 == 0:
            print(
                name,
                detail,
                len(rows),
                round(time.perf_counter() - start, 2),
                flush=True,
            )
    h, w = im.shape[:2]
    elapsed = time.perf_counter() - start
    cpu = platform.processor()
    try:
        with open("/proc/cpuinfo") as handle:
            cpu = next(
                line.split(":", 1)[1].strip()
                for line in handle
                if line.startswith("model name")
            )
    except (OSError, StopIteration):
        pass
    timing = dict(
        cpu=cpu,
        elapsed=elapsed,
        fps=len(rows) / elapsed,
        frames=len(rows),
        rss_bytes=peak,
        p50_ms=float(np.median(latencies)),
        p95_ms=float(np.percentile(latencies, 95)),
    )
    result = dict(
        sha256=digest,
        model_sha256=model,
        timing=timing,
        artifact=dict(rows=rows, w=w, h=h, fps=fps, duration=duration),
    )
    dump(cache, result)
    return result
