"""Paired line verification on fixed YOLOX-M detections. No new weights or labels for scoring repeats."""

import argparse
from pathlib import Path

from .benchmark import GROUPS, HOLDOUT, STORES, base_config, detect, frac
from .engine import Config
from .evaluate import DEV, SAMPLES, TEMPORAL, TEST, aggregate, measure, source
from .pipeline import dump, export, read, replay
from .report import report

OLD = DEV + TEST + TEMPORAL + tuple(STORES) + HOLDOUT
NEW = ("carts", "high")
PROFILES = ("crowd", "guard")
DEST = Path("results/guard")


def score(name, fresh=False):
    base = base_config(name) if name in OLD else Config(**read(f"configs/{name}.json"))
    path = source(name)
    run = detect(name, True, fresh)
    ref = read(f"fixtures/{name}.json")
    assert base.low == 0.08 and base.scale == 416 and ref.get("camera", name) == name
    for profile in PROFILES:
        cfg = base.model_copy(
            update=dict(detail=True, crowd=True, guard=profile == "guard")
        )
        sample = name in ("entrance", "carts")
        data = replay(
            name,
            cfg,
            **run["artifact"],
            video=f"sample/{name}.mp4" if sample else str(path),
        )
        for key in ("line", "zone"):
            if data["config"][key] != ref[key]:
                raise ValueError("Geometry changed between labeling and scoring")
        metrics = measure(data, ref)
        if profile == "crowd" and name in OLD and not fresh:
            archived = read(f"results/crowd/{name}-crowd.json")
            if metrics != archived["metrics"] or run["sha256"] != archived["sha256"]:
                raise ValueError(
                    f"Baseline changed for {name}. Use the released detections or --fresh."
                )
        values = {f["t"]: f["queue"] for f in data["frames"]}
        audit = [dict(**point, predicted=values[point["t"]]) for point in ref["queue"]]
        data["summary"].update(
            reference_source=ref["source"], comparison=metrics, audit=audit
        )
        data.update(sha256=run["sha256"], timing=run["timing"], metrics=metrics)
        if sample and cfg.guard:
            dump(SAMPLES / (name + ".json"), data)
            export(data, SAMPLES, name + "-")
            report(data, path, SAMPLES / (name + "-report.html"))
        if not sample and not (name in NEW and cfg.guard):
            data.pop("frames")
        dump(DEST / f"{name}-{profile}.json", data)
        print(
            name,
            profile,
            metrics["tp"],
            "matched,",
            metrics["missed"],
            "missed,",
            metrics["duplicates"] + metrics["false"],
            "extra,",
            data["summary"].get("held", 0),
            "held",
            flush=True,
        )


def combine():
    data = {n: {p: read(DEST / f"{n}-{p}.json") for p in PROFILES} for n in OLD + NEW}
    scores = {n: {p: d["metrics"] for p, d in runs.items()} for n, runs in data.items()}
    for group, names in GROUPS.items():
        scores[group] = {p: aggregate([scores[n][p] for n in names]) for p in PROFILES}
    dump(DEST / "scores.json", scores)
    dump(DEST / "diff.json", dict(guard=[False, True]))
    tables(data, scores)
    time_diagnostic(data)


def time_diagnostic(data):
    """Rescore both arms at observed centerline interpolation, keeping all proposals fixed."""
    from .evaluate import match

    lines = [
        "# Does the time of confirmation matter?",
        "",
        "The primary benchmark scores when each count is confirmed. This secondary diagnostic checks the same predictions at estimated line time. It was added after inspecting late confirmations. It cannot validate a change in counting accuracy. Neither totals nor decisions change.",
        "",
        "Both profiles share the same track histories. For each crossing use the last pair of observed anchors bracketing the centerline in the correct direction before confirmation. Interpolate linearly between their presentation times when that segment intersects the finite gate. Use the original confirmation time for missing brackets. A held event never contributes to the Guard score. Same direction, one-to-one, within one second as before.",
        "",
        "|Scene|Profile|Confirmed matches / extra|Estimated matches / extra|Missed at estimate|Fallbacks|",
        "|---|---|---:|---:|---:|---:|",
    ]
    results = {}
    for name in NEW + OLD:
        ref = read(f"fixtures/{name}.json")["crossings"]
        events = data[name]["guard"]["events"]
        results[name] = {}
        for profile in PROFILES:
            pred = []
            fallback = 0
            for e in events:
                kind = e.get("proposed", e["kind"]) if profile == "crowd" else e["kind"]
                if kind in ("entry", "exit"):
                    pred.append(dict(t=e.get("line_time", e["t"]), kind=kind))
                    fallback += "line_time" not in e
            measured = data[name][profile]["metrics"]
            assert len(pred) == measured["entries"] + measured["exits"]
            estimate = match(ref, pred)
            results[name][profile] = dict(**estimate, fallback=fallback)
            lines.append(
                f"|{name}|{profile}|{measured['tp']} / {measured['false'] + measured['duplicates']}|{estimate['tp']} / {estimate['false'] + estimate['duplicates']}|{estimate['missed']}|{fallback}|"
            )
    dump(DEST / "timing.json", results)
    (DEST / "timing.md").write_text("\n".join(lines) + "\n")


def tables(data, scores):
    lines = [
        "# Which passages can the operator trust?",
        "",
        "Crowd is the v1.1 reference. Guard reviews line events using the same boxes and timestamps. A held proposal stays in the evidence log and contributes no crossing. Missed passages still count against recall. All references are AI-assisted. The first two recordings are new checks. Each measures a different setting. [Protocol and limitations](../../docs/guard.md) · [Source credits](../../docs/recordings.md) · [Additional CCTV checks](../../docs/cctv.md)",
        "",
        "![Extra events and missed passages](crossings.svg)",
        "",
        "|View or repeat set|Profile|Ref in/out|Pred in/out|Abs error in/out|Match|Miss|Dup|Other extra|Held|Precision|Recall|F1|",
        "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    area = [
        "",
        "## Zone samples and alerts",
        "",
        "Both profiles use identical tracks for zone measurements. Peaks show people at seconds. Blank comparisons are undefined. The checkout set includes startup and people being served. Door and aisle zones measure presence only.",
        "",
        "|View or set|Seconds sampled|MAE|Ref peak|Pred peak|Timing error (s)|Alerts ref/pred|False/missed|Seen/gap (s)|",
        "|---|---:|---:|---|---|---:|---:|---:|---:|",
    ]
    for n in (*NEW, "all-doorways", "all-checkouts", "regression", "development", *OLD):
        for p in PROFILES:
            m = scores[n][p]
            held = sum(
                data[k][p]["summary"].get("held", 0) for k in GROUPS.get(n, (n,))
            )
            label = n if n in GROUPS else f"[{n}]({n}-{p}.json)"
            lines.append(
                f"|{label}|{p}|{m['ref_entries']}/{m['ref_exits']}|{m['entries']}/{m['exits']}|{m['abs_entries']}/{m['abs_exits']}|{m['tp']}|{m['missed']}|{m['duplicates']}|{m['false']}|{held}|{frac(m['precision'])}|{frac(m['recall'])}|{frac(m['f1'])}|"
            )
        peak = (
            "—|—|—"
            if n in GROUPS
            else f"{m['ref_peak']} @ {m['ref_peak_t']}|{m['peak']} @ {m['peak_t']}|{frac(m['peak_time_error'])}"
        )
        area.append(
            f"|{n}|{m['samples']}|{frac(m['mae'])}|{peak}|{m['ref_alerts']}/{m['alerts']}|{m['false_alerts']}/{m['missed_alerts']}|{m['observed_s']:.1f}/{m['missing_s']:.1f}|"
        )
    perf = [
        "",
        "## Fresh offline inference on the new recordings",
        "",
        "YOLOX-M on one ONNX Runtime CPU thread per job. Decode + detect FPS includes RSS sampling, excludes model loading, association, verification, delivery and export. Detection latency includes pre/postprocessing. No warm-up or frame skipping. Shared host under variable load.",
        "",
        "|Recording|Frames|Input FPS|Decode + detect FPS|Detection p50/p95 ms|Peak RSS MiB|CPU|",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for name in NEW:
        d = data[name]["guard"]
        t = d["timing"]
        perf.append(
            f"|{name}|{t['frames']}|{d['fps']:g}|{t['fps']:.2f}|{t['p50_ms']:.1f}/{t['p95_ms']:.1f}|{t['rss_bytes'] / 2**20:.1f}|{t['cpu']}|"
        )
    (DEST / "README.md").write_text("\n".join(lines + area + perf) + "\n")
    plot(scores)


def plot(scores):
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Doorway matches, extra predictions and misses" viewBox="0 0 1000 360"><rect width="1000" height="360" rx="18" fill="#081f27"/><g font-family="Arial,sans-serif" font-weight="bold" fill="#f8ffff">'
    ]

    def label(x, y, text, size=21, color="#f8ffff"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{text}</text>'
        )

    label(35, 52, "Four original supermarket doors", 31)
    label(
        35,
        88,
        "Directional events   /   AI-assisted visual reference   /   One-second tolerance",
        20,
        "#bdd2d2",
    )
    for i, (key, title) in enumerate(
        [("tp", "Matches"), ("extra", "Extra predictions"), ("missed", "Misses")]
    ):
        x = 190 + i * 265
        label(x, 147, title)
        for j, p in enumerate(PROFILES):
            m = scores["all-doorways"][p]
            value = m.get(key, m["duplicates"] + m["false"])
            y = 201 + j * 58
            if not i:
                label(35, y, p.title())
            color = "#7bebc6" if i == 0 else "#ffca79"
            svg.append(
                f'<rect x="{x}" y="{y - 20}" width="{value * 17}" height="22" fill="{color}" rx="5"/>'
            )
            label(x + value * 17 + 13, y, str(value), 21, color)
    label(
        35,
        322,
        "Same recordings and detections in both runs. Uncertain events stay available for review.",
        19,
        "#bdd2d2",
    )
    (DEST / "crossings.svg").write_text("\n".join(svg + ["</g></svg>"]) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Re-run detection, not just tracking and event scoring",
    )
    parser.add_argument("--tables", action="store_true")
    args = parser.parse_args()
    DEST.mkdir(exist_ok=True, parents=True)
    if not args.tables:
        for name in OLD + NEW:
            score(name, args.fresh)
    combine()
