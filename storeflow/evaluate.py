"""Reproducible paired evaluation. Reference annotations never enter inference."""

from pathlib import Path
import argparse
from hashlib import sha256
import json
import numpy as np
from scipy.optimize import linear_sum_assignment
from .engine import Config
from .detector import Detector, SHA256
from .pipeline import OUT, read, dump, frames, replay, export

SAMPLES = Path("web/sample")
DEV = ("door", "queue")
TEST = ("normal", "dim", "stress")
TEMPORAL = ("later",)
RESULTS = Path("results")


def source(name):
    return (
        SAMPLES if name in (*DEV, "entrance", "checkout", "carts") else Path("fixtures")
    ) / f"{name}.mp4"


def detections(name, cfg, refresh=False):
    path = source(name)
    digest = sha256(path.read_bytes()).hexdigest()
    cache = OUT / f"{digest}-{SHA256}-{cfg.low}-{cfg.scale}.json"
    if not refresh and cache.exists():
        return read(cache)
    OUT.mkdir(exist_ok=True)
    det = Detector(cfg)
    rows = []
    for t, im, fps, duration in frames(path):
        rows.append((t, det(im)))
        if len(rows) % 50 == 0:
            print(name, len(rows), flush=True)
    h, w = im.shape[:2]
    item = dict(rows=rows, w=w, h=h, fps=fps, duration=duration)
    dump(cache, item)
    return item


def match(ref, pred, tol=1.0):
    """Maximize valid pairs then minimize total offset. Already partitioned by camera."""

    def valid(r, p):
        return r["kind"] == p["kind"] and abs(r["t"] - p["t"]) <= tol

    cost = np.array(
        [
            [
                abs(r["t"] - p["t"]) if valid(r, p) else (tol + 1) * (len(ref) + 1)
                for p in pred
            ]
            for r in ref
        ]
    )
    pairs = []
    if ref and pred:
        pairs = [
            (int(i), int(j))
            for i, j in zip(*linear_sum_assignment(cost))
            if cost[i, j] <= tol
        ]
    missed = [r for i, r in enumerate(ref) if all(i != k for k, _ in pairs)]
    extra = [p for j, p in enumerate(pred) if all(j != k for _, k in pairs)]
    duplicates = [p for p in extra if any(valid(r, p) for r in ref)]
    return dict(
        tp=len(pairs),
        missed=len(missed),
        duplicates=len(duplicates),
        false=len(extra) - len(duplicates),
        errors=dict(missed=missed, unmatched=extra),
    )


def alert_ref(points, cfg):
    start = None
    alerts = []
    fired = False
    for row in points:
        if row["count"] < cfg.threshold:
            start = None
            fired = False
        else:
            if start is None:
                start = row["t"]
            if row["t"] - start >= cfg.hold - 1e-6 and not fired:
                fired = True
                alerts.append(dict(t=row["t"], kind="alert"))
    return alerts


def ratios(row):
    p = row["entries"] + row["exits"]
    r = row["ref_entries"] + row["ref_exits"]
    tp = row["tp"]
    return dict(
        precision=tp / p if p else None,
        recall=tp / r if r else None,
        f1=2 * tp / (p + r) if p + r else None,
        mae=row["queue_abs"] / row["samples"] if row["samples"] else None,
    )


def measure(data, ref):
    pred = [e for e in data["events"] if e["kind"] in ("entry", "exit")]
    result = match(ref["crossings"], pred)
    q = ref["queue"]
    values = {f["t"]: f["queue"] for f in data["frames"]}
    if not q or [r["t"] for r in q] != list(range(int(data["duration"]))):
        raise ValueError("Expected one ordered reference sample every full second")
    if any(r["t"] not in values for r in q):
        raise ValueError("A reference time is missing from the source")
    summary = data["summary"]
    alerts = alert_ref(q, Config(**data["config"]))
    pred_alerts = [e for e in data["events"] if e["kind"] == "alert"]
    a = match(alerts, pred_alerts)
    for kind, key in [("entry", "entries"), ("exit", "exits")]:
        result[key] = summary[key]
        result["ref_" + key] = sum(e["kind"] == kind for e in ref["crossings"])
        result["abs_" + key] = abs(summary[key] - result["ref_" + key])
    peak = max(q, key=lambda x: x["count"])
    result.update(
        queue_abs=sum(abs(x["count"] - values[x["t"]]) for x in q if x["t"] in values),
        samples=sum(x["t"] in values for x in q),
        peak=summary["peak"],
        ref_peak=peak["count"],
        peak_t=summary["peak_t"],
        ref_peak_t=peak["t"],
        peak_time_error=round(abs(summary["peak_t"] - peak["t"]), 3)
        if summary["peak"] and peak["count"]
        else None,
        alerts=len(pred_alerts),
        ref_alerts=len(alerts),
        false_alerts=len(pred_alerts) - a["tp"],
        missed_alerts=a["missed"],
        observed_s=summary["observed_s"],
        missing_s=summary["missing_s"],
        reviews=summary["reviews"],
    )
    result.update(ratios(result))
    return result


def aggregate(rows):
    keys = "entries exits ref_entries ref_exits abs_entries abs_exits tp missed duplicates false queue_abs samples alerts ref_alerts false_alerts missed_alerts observed_s missing_s reviews"
    total = {k: sum(r[k] for r in rows) for k in keys.split()}
    total.update(ratios(total))
    return total


def run_scene(name, refresh=False):
    ref = read(f"fixtures/{name}.json")
    base = read("configs/queue.json" if name == "queue" else "configs/door.json")
    if name in TEMPORAL:
        # Freeze all original passage settings, including both geometry rules.
        base.update(id=name, name="Market passage, later")
    elif name not in DEV:
        base.update(
            id=name,
            name=name.title(),
            line=ref["line"],
            zone=ref["zone"],
            initial=None,
            coverage=False,
        )
    adjusted = Config(**base)
    if (
        adjusted.model_dump(mode="json")["line"] != ref["line"]
        or adjusted.model_dump(mode="json")["zone"] != ref["zone"]
    ):
        raise ValueError(f"Reference geometry differs for {name}")
    baseline = adjusted.model_copy(update={"iou": 0.45})
    artifact = detections(name, adjusted, refresh)
    results = {}
    for variant, cfg in [("baseline", baseline), ("adjusted", adjusted)]:
        uid = "baseline" if name == "door" and variant == "baseline" else name
        data = replay(uid, cfg, **artifact, video=f"sample/{name}.mp4")
        scores = measure(data, ref)
        results[variant] = scores
        if name in DEV and (variant == "adjusted" or name == "door"):
            audit = read("fixtures/audit.json")[name]
            values = {f["t"]: f["queue"] for f in data["frames"]}
            data["summary"]["audit"] = [
                dict(**a, predicted=values[a["t"]]) for a in audit
            ]
            data["summary"]["reference_source"] = ref["source"]
            data["summary"]["comparison"] = scores
            dump(SAMPLES / (uid + ".json"), data)
            if variant == "adjusted":
                export(data, SAMPLES, uid + "-")
        dump(
            RESULTS / f"{name}-{variant}.json",
            dict(
                config=cfg.model_dump(),
                events=data["events"],
                metrics=scores,
                sha256=sha256(source(name).read_bytes()).hexdigest(),
            ),
        )
    return results


def compare():
    ref = read("fixtures/door.json")
    base = read(SAMPLES / "baseline.json")
    adj = read(SAMPLES / "door.json")
    diff = {
        k: [v, adj["config"][k]]
        for k, v in base["config"].items()
        if v != adj["config"][k]
    }
    assert list(diff) == ["iou"]

    def nearby(events):
        return sum(
            abs(e["t"] - 3.6) <= 1 and e["kind"] in ("entry", "exit") for e in events
        )

    comparison = dict(
        t=3.6,
        kind="crossings",
        expected=nearby(ref["crossings"]),
        baseline=nearby(base["events"]),
        adjusted=nearby(adj["events"]),
        diff=diff,
        explanation="Two visitors walk right together. The stricter overlap requirement breaks a track before the second crossing. A lower threshold keeps both passages here but can join neighboring tracks.",
    )
    dump(SAMPLES / "comparison.json", comparison)
    dump(RESULTS / "diff.json", diff)


def tables(scores):
    lines = [
        "# Original IoU comparison against AI-assisted visual labels\n\nFor the expanded benchmark see [crowd results](crowd/README.md).",
        "",
        "Each result uses the same pixels, detections and time grid within each pair. The held-out total covers normal, dim and stress. Later is a separate time window with the development camera calibration frozen. All clips share venues with development footage. Zone counts are sampled once a second. E and X are entries and exits. Values use E / X. Errors are absolute values summed per clip. Micro averages pool events.",
        "",
        "![Crossings matched](matches.svg)",
        "",
        "| Scene | IoU | Reference | Predicted | Errors | Precision | Recall | F1 | Miss | Duplicate | Other false |",
        "|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    zones = [
        "",
        "## Presence in the marked area",
        "",
        "Peak columns give people at first peak time in seconds. Timing error is absolute, even if the height differs. Alert counts use reference / predicted / false / missed. Duration uses observed / missing seconds.",
        "",
        "| Scene | IoU | Samples | MAE | Reference peak | Predicted peak | Timing error | Alerts | Duration |",
        "|---|---:|---:|---:|---|---|---:|---|---|",
    ]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="860" height="430" viewBox="0 0 860 430"><rect width="100%" height="100%" rx="15" fill="#081f27"/><g fill="white" font-family="sans-serif"><text x="34" y="42" font-size="22" font-weight="bold">Passages matched within ±1 s</text><text x="494" y="42" fill="#bdd2d2">Baseline 0.45</text><text x="645" y="42" fill="#7bebc6">Adjusted 0.30</text>'
    ]

    def fmt(x):
        return "—" if x is None else f"{x:.3f}"

    for i, name in enumerate([*DEV, *TEST, "held-out", *TEMPORAL]):
        for j, (variant, iou) in enumerate([("baseline", 0.45), ("adjusted", 0.30)]):
            s = scores[name][variant]
            label = f"{name} | {iou:.2f}"
            lines.append(
                f"| {label} | {s['ref_entries']} / {s['ref_exits']} | {s['entries']} / {s['exits']} | {s['abs_entries']} / {s['abs_exits']} | {fmt(s['precision'])} | {fmt(s['recall'])} | {fmt(s['f1'])} | {s['missed']} | {s['duplicates']} | {s['false']} |"
            )
            if name != "held-out":
                zones.append(
                    f"| {label} | {s['samples']} | {fmt(s['mae'])} | {s['ref_peak']} at {s['ref_peak_t']} | {s['peak']} at {s['peak_t']} | {fmt(s['peak_time_error'])} | {s['ref_alerts']} / {s['alerts']} / {s['false_alerts']} / {s['missed_alerts']} | {s['observed_s']:.1f} / {s['missing_s']:.1f} |"
                )
            else:
                zones.append(
                    f"| {label} | {s['samples']} | {fmt(s['mae'])} | — | — | — | {s['ref_alerts']} / {s['alerts']} / {s['false_alerts']} / {s['missed_alerts']} | {s['observed_s']:.1f} / {s['missing_s']:.1f} |"
                )
            y = 74 + 48 * i + j * 17
            if not j:
                svg.append(f'<text x="34" y="{y + 19}">{name.title()}</text>')
            width = 550 * (s["recall"] or 0)
            color = "#7bebc6" if j else "#bdd2d2"
            svg.append(
                f'<rect x="156" y="{y}" width="{width}" height="11" rx="4" fill="{color}"/><text x="730" y="{y + 11}" font-size="14" fill="{color}">{s["tp"]} / {s["ref_entries"] + s["ref_exits"]}</text>'
            )
    (RESULTS / "matches.svg").write_text("".join(svg) + "</g></svg>\n")
    (RESULTS / "README.md").write_text(
        "\n".join(
            lines
            + zones
            + [
                "",
                "[Method and limitations](../docs/evaluation.md) · [RTSP measurements](live.md)",
                "",
            ]
        )
    )
    dump(RESULTS / "scores.json", scores)


if __name__ == "__main__":
    from .report import report

    p = argparse.ArgumentParser()
    p.add_argument("--fresh", action="store_true", help="Bypass pixel inference cache")
    args = p.parse_args()
    RESULTS.mkdir(exist_ok=True)
    scores = {n: run_scene(n, args.fresh) for n in DEV + TEST + TEMPORAL}
    scores["held-out"] = {
        v: aggregate([scores[n][v] for n in TEST]) for v in ["baseline", "adjusted"]
    }
    compare()
    tables(scores)
    for n in DEV:
        report(read(SAMPLES / (n + ".json")), source(n), SAMPLES / (n + "-report.html"))
    print(json.dumps(scores["held-out"], indent=2))
