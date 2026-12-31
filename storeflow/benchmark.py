"""Paired inference on real recordings. Each decoder pass uses source timestamps."""

import platform
import time
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
import psutil

from .detector import Detector, info
from .engine import Config
from .evaluate import DEV, SAMPLES, TEMPORAL, TEST, aggregate, measure, source
from .pipeline import OUT, dump, export, frames, read, replay
from .report import report


def detect(name, detail, fresh=False):
    cv2.setNumThreads(1)
    cfg = Config(**read("configs/door.json"), detail=detail)
    path = source(name)
    digest = sha256(path.read_bytes()).hexdigest()
    model = info(detail)[1]
    cache = OUT / f"v11-{digest}-{model}-{cfg.low}.json"
    if cache.exists() and not fresh:
        item = read(cache)
        if item["sha256"] != digest or item["model_sha256"] != model:
            raise ValueError("Mismatched detection cache")
        return item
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


STORES = {
    "entrance": "Store entrance",
    "entrance2": "March ARB lobby",
    "exit": "Exit mat",
    "checkout": "Checkout line",
    "lane": "Checkout lanes",
}
HOLDOUT = ("lobby", "register")
GROUPS = {
    "final-check": HOLDOUT,
    "development": DEV,
    "regression": TEST,
    "later-window": TEMPORAL,
    "supermarkets": tuple(STORES),
    "doorways": ("entrance", "entrance2", "exit"),
    "checkouts": ("checkout", "lane"),
    "all-doorways": ("entrance", "entrance2", "exit", "lobby"),
    "all-checkouts": ("checkout", "lane", "register"),
    "all-stores": tuple(STORES) + HOLDOUT,
}
PROFILES = {
    "legacy": (False, False),
    "tracker": (False, True),
    "detail": (True, False),
    "crowd": (True, True),
    "steady": (True, True),
}
DEST = Path("results/crowd")


def base_config(name):
    if name in STORES or name in HOLDOUT:
        base = read(f"configs/{name}.json")
    else:
        base = read(f"results/{name}-adjusted.json")["config"]
    return Config(**base)


def score_scene(name, fresh=False):
    base = base_config(name)
    if base.low != 0.08 or base.scale != 416:
        raise ValueError(
            "This paired benchmark requires the original detector settings."
        )
    scores = {}
    artifacts = {}
    for profile, (detail, crowd) in PROFILES.items():
        cfg = base.model_copy(
            update=dict(detail=detail, crowd=crowd, steady=profile == "steady")
        )
        if detail not in artifacts:
            artifacts[detail] = detect(name, detail, fresh)
        run = artifacts[detail]
        path = source(name)
        sample = name in ("entrance", "checkout") and profile == "crowd"
        video = f"sample/{name}.mp4" if sample else str(path)
        data = replay(name, cfg, **run["artifact"], video=video)
        reference = read(f"fixtures/{name}.json")
        for k in ("zone", "line"):
            if data["config"][k] != reference[k]:
                raise ValueError("Calibration and labeled geometry differ")
        metrics = measure(data, reference)
        scores[profile] = metrics
        values = {f["t"]: f["queue"] for f in data["frames"]}
        audit = [
            dict(**point, predicted=values[point["t"]]) for point in reference["queue"]
        ]
        data["summary"].update(
            reference_source=reference["source"], comparison=metrics, audit=audit
        )
        data.update(sha256=run["sha256"], timing=run["timing"], metrics=metrics)
        if sample and name != "entrance":
            dump(SAMPLES / (name + ".json"), data)
            export(data, SAMPLES, name + "-")
            report(data, path, SAMPLES / (name + "-report.html"))
        if name != "stress" or profile not in ("legacy", "crowd"):
            data.pop("frames")
        dump(DEST / f"{name}-{profile}.json", data)
        print(
            name,
            profile,
            metrics["tp"],
            "matches,",
            metrics["missed"],
            "missed,",
            metrics["duplicates"] + metrics["false"],
            "extra, zone MAE",
            round(metrics["mae"], 3),
            flush=True,
        )
    return scores


def combine():
    scores = {
        n: {
            profile: read(DEST / f"{n}-{profile}.json")["metrics"]
            for profile in PROFILES
        }
        for n in DEV + TEST + TEMPORAL + tuple(STORES) + HOLDOUT
    }
    for group, names in GROUPS.items():
        scores[group] = {p: aggregate([scores[n][p] for n in names]) for p in PROFILES}
    dump(DEST / "scores.json", scores)
    dump(
        DEST / "profiles.json",
        {
            p: dict(detail=d, crowd=c, steady=p == "steady", model_sha256=info(d)[1])
            for p, (d, c) in PROFILES.items()
        },
    )
    tables(scores)


def frac(n):
    return f"{n:.3f}" if n is not None else "—"


def plot(scores):
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1050 418" role="img" aria-label="Crossing matches and extra predictions on the same three clips">',
        '<rect width="1050" height="418" rx="18" fill="#081f27"/>',
        '<g font-family="Arial,sans-serif" fill="#f8ffff">',
    ]

    def label(x, y, title, size=19, color="#f8ffff", weight=600):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}">{title}</text>'
        )

    label(36, 52, "How many crossings matched?", 30)
    label(
        36,
        86,
        "Three repeat clips  /  20 visually labeled crossings  /  Same direction within one second",
        20,
        "#bdd2d2",
        400,
    )
    label(765, 129, "Matched", 16, "#7bebc6")
    label(890, 129, "Extra", 16, "#ffca79")
    for i, (key, title) in enumerate(
        [
            ("legacy", "Original"),
            ("tracker", "Tracker only"),
            ("detail", "Detector path only"),
            ("crowd", "Crowd"),
            ("steady", "With persistence"),
        ]
    ):
        m = scores["regression"][key]
        y = 158 + i * 46
        label(36, y + 7, title, 20)
        for length, color in [(20, "#284b53"), (m["tp"], "#7bebc6")]:
            svg.append(
                f'<rect x="265" y="{y - 10}" width="{23 * length}" height="20" rx="5" fill="{color}"/>'
            )
        label(765, y + 7, f"{m['tp']} / 20", 21)
        label(890, y + 7, str(m["duplicates"] + m["false"]), 21, "#ffca79")
    label(
        36,
        395,
        "Extra predictions include duplicates and unrelated events. Supermarket clips are scored separately.",
        17,
        "#bdd2d2",
        400,
    )
    (DEST / "crowd.svg").write_text("\n".join(svg + ["</g></svg>"]) + "\n")


def tables(scores):
    plot(scores)
    lines = [
        "# Recorded crowd benchmark",
        "",
        "See the [method and limits](../../docs/crowd.md) and [supermarket sources](../../docs/supermarkets.md). Each clip has five runs. Legacy reproduces v1.0 at IoU 0.30. Tracker switches association and clipped-edge handling only. Detail switches to the entire high-resolution detector path only. Crowd uses both. Steady adds a persistence rule. References are AI-assisted visual estimates.",
        "",
        "Doorways and checkouts form the first supermarket split. The final check contains two additional recordings, excluded from those totals. The three rows starting with all- include that final pair for descriptive totals. Checkout crossings are movements across the aisle or boundary, separate from zone presence. All scores include startup. Dashes mark undefined values.",
        "",
        "![Matches out of twenty and extra predictions](crowd.svg)",
        "",
        "## Directional events",
        "",
        "|Set or camera|Profile|Ref in/out|Pred in/out|Abs error in/out|TP|Miss|Dup|Other FP|Precision|Recall|F1|",
        "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    zone = [
        "",
        "## Zone samples and alerts",
        "",
        "Peak cells show first count at time in seconds. Sampled reference peaks can miss between-second changes. An alert more than one second late contributes both a missed reference and a false prediction.",
        "",
        "|Set or camera|Profile|Samples|MAE|Ref peak|Measured peak|Timing error (s)|Alerts ref / pred|False / missed|Seen / gap (s)|",
        "|---|---|---:|---:|---|---|---:|---|---|---|",
    ]
    for n in [*GROUPS, *DEV, *TEST, *TEMPORAL, *STORES, *HOLDOUT]:
        for profile in PROFILES:
            m = scores[n][profile]
            label = n if n in GROUPS else f"[{n}]({n}-{profile}.json)"
            lines.append(
                f"|{label}|{profile}|{m['ref_entries']}/{m['ref_exits']}|{m['entries']}/{m['exits']}|{m['abs_entries']}/{m['abs_exits']}|{m['tp']}|{m['missed']}|{m['duplicates']}|{m['false']}|{frac(m['precision'])}|{frac(m['recall'])}|{frac(m['f1'])}|"
            )
            peak = (
                "—|—|—"
                if n in GROUPS
                else f"{m['ref_peak']} @ {m['ref_peak_t']}|{m['peak']} @ {m['peak_t']}|{frac(m['peak_time_error'])}"
            )
            zone.append(
                f"|{label}|{profile}|{m['samples']}|{frac(m['mae'])}|{peak}|{m['ref_alerts']} / {m['alerts']}|{m['false_alerts']} / {m['missed_alerts']}|{m['observed_s']:.1f} / {m['missing_s']:.1f}|"
            )
    perf = [
        "",
        "## CPU measurements",
        "",
        "One ONNX Runtime thread per detector. All frames decoded, no warmup or skips. Latency covers resize, inference, box decoding and suppression. FPS includes video decode and RSS sampling, excludes model load, association, export and UI. RSS is sampled after frames in a process that runs Tiny then M. Hosts can vary across clips.",
        "",
        "|Camera|Detector|Frames|p50 / p95 ms|Decode + detect FPS|Peak RSS MiB|CPU|",
        "|---|---|---:|---|---:|---:|---|",
    ]
    for n in DEV + TEST + TEMPORAL + tuple(STORES) + HOLDOUT:
        for p in ("legacy", "detail"):
            data = read(DEST / f"{n}-{p}.json")
            t = data["timing"]
            perf.append(
                f"|{n}|{data['summary']['model']}|{t['frames']}|{t['p50_ms']:.1f} / {t['p95_ms']:.1f}|{t['fps']:.2f}|{t['rss_bytes'] / 2**20:.1f}|{t['cpu']}|"
            )
    (DEST / "README.md").write_text("\n".join(lines + zone + perf) + "\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--tables", action="store_true")
    args = parser.parse_args()
    DEST.mkdir(exist_ok=True, parents=True)
    if not args.tables:
        for scene in DEV + TEST + TEMPORAL + tuple(STORES) + HOLDOUT:
            score_scene(scene, args.fresh)
    combine()
