"""Validate the sanitized RTSP evidence and regenerate its operator timeline."""

from collections import Counter
from pathlib import Path
import json
import math
import statistics


def read(name):
    return json.loads(Path(name).read_text())


def verify(summary, replay):
    assert summary["id"] == replay["id"]
    assert replay["synthetic"] and replay["mode"] == "recorded"
    assert summary["timeline"] == replay["timeline"]
    cut, gap, up, recovery = replay["timeline"]
    assert [e["kind"] for e in replay["timeline"]] == [
        "stopped",
        "gap",
        "restored",
        "recovery",
    ]
    assert cut["t"] < gap["t"] < up["t"] < recovery["t"]
    for name, camera in replay["cameras"].items():
        frames = camera["frames"]
        assert all(a["t"] < b["t"] for a, b in zip(frames, frames[1:]))
        online = [f for f in frames if f["state"] == "online"]
        measured = summary["cameras"][name]
        assert len(online) == camera["processed"] == measured["processed"]
        assert (
            measured["decoded"]
            == len(online) + measured["dropped"] + measured["pending"]
        )
        latency = measured["processing_ms"]["p50"]
        assert (
            abs(statistics.median(f["processing_ms"] for f in online) - latency) < 0.001
        )
        sprites = camera["sprites"]
        assert all(any(f["t"] == s["t"] for f in online) for s in sprites)
        if name == "queue":
            assert len(online) == len(frames)
            assert (
                sum(cut["t"] <= f["t"] < up["t"] for f in online)
                == summary["summary"]["other_frames"]
                > 0
            )
            continue
        missing = [f for f in frames if gap["t"] <= f["t"] < recovery["t"]]
        assert missing and not any(f["state"] == "online" for f in missing)
        assert all(
            f["queue"] is None and f["visible"] is None and f["occupancy"] is None
            for f in missing
        )
        before = max((f for f in online if f["t"] < gap["t"]), key=lambda f: f["t"])
        after = next(f for f in online if f["t"] == recovery["t"])
        assert before["epoch"] + 1 == after["epoch"] and after["occupancy"] is None
        assert all(before[k] == after[k] for k in ("entries", "exits", "above"))
        assert not any(
            gap["t"] <= e["t"] < recovery["t"]
            and e["kind"] in ("entry", "exit", "alert")
            for e in camera["events"]
        )


def chart(replay):
    cut, gap, up, recovery = [e["t"] for e in replay["timeline"]]
    start, end = math.floor(cut) - 4, math.ceil(recovery) + 4
    scale = 776 / (end - start)

    def x(t):
        return 154 + scale * (t - start)

    def label(px, py, copy, color="#BDD2D2", size=15):
        return f'<text x="{px:.1f}" y="{py}" font-size="{size}" fill="{color}">{copy}</text>'

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="980" height="340" viewBox="0 0 980 340">',
        '<rect width="980" height="340" fill="#081F27" rx="14"/>',
        '<g font-family="Arial,sans-serif">',
        label(34, 42, "When the entrance went offline", "#FFFFFF", 24),
        label(
            34,
            72,
            "Processed frames per second  /  simulated RTSP feed  /  synthetic footage",
        ),
        f'<rect x="{x(gap):.1f}" y="86" width="{(recovery - gap) * scale:.1f}" height="145" fill="#542F35"/>',
        label(
            x(gap) + 20,
            126,
            f"No door evidence for {recovery - gap:.2f} seconds",
            "#FFA599",
            18,
        ),
    ]
    densities = {
        name: Counter(int(f["t"]) for f in camera["frames"] if f["state"] == "online")
        for name, camera in replay["cameras"].items()
    }
    peak = max(max(counts.values()) for counts in densities.values())
    for name, y in [("door", 150), ("queue", 230)]:
        counts = densities[name]
        out.append(
            label(
                34, y - 15, "Entrance" if name == "door" else "Checkout", "#FFFFFF", 18
            )
        )
        for second in range(start, end):
            h = 54 * counts[second] / peak
            out.append(
                f'<rect x="{x(second) + 2:.1f}" y="{y - h:.1f}" width="{scale - 4:.1f}" height="{h:.1f}" rx="2" fill="#7BEBC6"/>'
            )
            if h:
                over = h < 17
                out.append(
                    label(
                        x(second) + scale / 2 - 4,
                        y - 18 if over else y - 6,
                        counts[second],
                        "#FFFFFF" if over else "#081F27",
                        14,
                    )
                )
    for second in range(start, end, 2):
        out.append(label(x(second), 253, f"{second}s"))
    out.extend(
        [
            label(
                34,
                304,
                f"Publisher stopped at {cut:.2f}s   /   restored at {up:.2f}s   /   first usable frame at {recovery:.2f}s",
                "#FFFFFF",
                18,
            ),
            "</g></svg>",
        ]
    )
    Path("results/live.svg").write_text("\n".join(out) + "\n")


def main():
    replay, full = read("web/sample/live.json"), read("results/live.json")
    verify(full, replay)
    chart(replay)
    lines = [
        "# Measured RTSP throughput",
        "",
        "![Frame counts around the interruption](live.svg)",
        "",
        "A single YOLOX-Tiny ONNX session serves both cameras. Latencies are milliseconds, p50 / p95. FPS includes connection setup and outages. The input rate was 4 FPS per feed.",
        "",
        "| Run | Camera | Seconds | Processed / decoded | Dropped | FPS | Inference | Processing | Decode to result |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    resources = []
    for title, file in [
        ("Single", "live-single"),
        ("Disconnect", "live"),
        ("Stall", "live-stuck"),
    ]:
        run = read("results/" + file + ".json")
        resources.append(
            f"| [{title}]({file}.json) | {run['peak_rss_mib']:.2f} | {run['peak_disk_mib']:.2f} |"
        )
        for name, m in run["cameras"].items():
            latency = " | ".join(
                f"{m[k]['p50']:.1f} / {m[k]['p95']:.1f}"
                for k in ("inference_ms", "processing_ms", "decoded_to_result_ms")
            )
            lines.append(
                f"| {title} | {name} | {run['duration']:.2f} | {m['processed']} / {m['decoded']} | {m['dropped']} | {m['fps']:.2f} | {latency} |"
            )
    s = full["summary"]
    quota = full.get("cpu_quota")
    hardware = full["cpu"]
    if quota and quota.split()[0] != "max":
        amount, period = map(float, quota.split())
        hardware += f" with a {amount / period:g}-core CPU quota"
    lines += [
        "",
        f"The publisher was down for **{s['source_down_s']:.2f} s**. The entrance reader detected loss after {s['detect_s']:.3f} s. A fresh frame arrived {s['reconnect_s']:.2f} s after restart. The flagged gap lasted {s['offline_s']:.2f} s. Checkout processed **{s['other_frames']} frames** while the entrance publisher was down.",
        "",
        "| Trial | Sampled RSS peak (MiB) | Sampled data peak (MiB) |",
        "|---|---:|---:|",
        *resources,
        "",
        f"{hardware}. {full['backend']}, 416 × 416 model input. Local simulated streams only. [Boundaries and reproduction](../docs/live.md).",
        "",
    ]
    Path("results/live.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
