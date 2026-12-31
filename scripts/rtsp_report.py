"""Validate the sanitized RTSP evidence and regenerate its operator timeline."""

from collections import Counter
import hashlib
from pathlib import Path
import json
import math
import statistics


def read(name):
    return json.loads(Path(name).read_text())


def verify_inputs(run):
    assert run["synthetic"] is False
    assert run["source"] == "loopback-recordings"
    assert run["source_fps"] in (3, 4)
    assert run["recording_sha256"].keys() == run["cameras"].keys()
    if run["fault"]:
        assert [event["kind"] for event in run["timeline"]] == [
            "stopped",
            "gap",
            "restored",
            "recovery",
        ]
        assert run["summary"]["other_frames"] > 0
        assert run["summary"]["reconnect_s"] > 0
    for name, measured in run["cameras"].items():
        with Path(f"web/sample/{name}.mp4").open("rb") as recording:
            digest = hashlib.file_digest(recording, "sha256").hexdigest()
        assert digest == run["recording_sha256"][name], f"Changed recording: {name}"
        assert run["stretch"][name] >= 1
        assert measured["processed"] > 0
        assert measured["pending"] >= 0
        assert measured["decoded"] == sum(
            measured[key] for key in ("processed", "dropped", "pending")
        )


def verify(summary, replay):
    verify_inputs(summary)
    assert summary["id"] == replay["id"]
    assert replay["synthetic"] is False and replay["mode"] == "recorded"
    assert replay["source"] == summary["source"]
    assert replay["allow_reconciliation"] is False
    assert replay["summary"] == summary["summary"]
    assert replay["cameras"].keys() == summary["cameras"].keys() == {"door", "queue"}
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
        assert camera["config"]["synthetic"] is False
        assert camera["config"]["coverage"] is False
        assert all(f["occupancy"] is None for f in frames)
        assert all(a["t"] < b["t"] for a, b in zip(frames, frames[1:]))
        online = [f for f in frames if f["state"] == "online"]
        measured = summary["cameras"][name]
        assert len(online) == camera["processed"] == measured["processed"]
        latency = measured["processing_ms"]["p50"]
        assert (
            abs(statistics.median(f["processing_ms"] for f in online) - latency) < 0.001
        )
        sprites = camera["sprites"]
        assert sprites and all(any(f["t"] == s["t"] for f in online) for s in sprites)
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
        label(34, 42, "When the passage camera went offline", "#FFFFFF", 24),
        label(
            34,
            72,
            "Processed frames per second  /  local RTSP test  /  real recordings played in slow motion",
        ),
        f'<rect x="{x(gap):.1f}" y="86" width="{(recovery - gap) * scale:.1f}" height="145" fill="#542F35"/>',
        label(
            x(gap) + 60,
            126,
            f"Passage offline for {recovery - gap:.2f} seconds",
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
                22,
                y - 15,
                "Market passage" if name == "door" else "Waiting area",
                "#FFFFFF",
                16,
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


def drop_summary(run):
    counts = list(run["cameras"].values())
    decoded = sum(c["decoded"] for c in counts)
    dropped = sum(c["dropped"] for c in counts)
    return f"{dropped} of {decoded} decoded frames ({100 * dropped / decoded:.1f}%)"


def main():
    replay, full = read("web/sample/live.json"), read("results/live.json")
    verify(full, replay)
    chart(replay)
    lines = [
        "# Measured RTSP throughput",
        "",
        "![Frame counts around the interruption](live.svg)",
        "",
        "Two local publishers sent real recordings of a market passage and an outdoor waiting area. One YOLOX-Tiny ONNX session served both feeds. Latencies are milliseconds, p50 / p95. Effective FPS includes connection setup and outages.",
        "",
        "Each clip plays forward once. The duration factor gives the playback seconds per recorded second. Slow playback can hold the same source frame across successive timestamps. The test measures stream recovery and processing speed. Both views have partial coverage, so occupancy stays unknown.",
        "",
        "| Run · input FPS | Camera | Duration factor | Seconds | Processed / decoded | Dropped | Effective FPS | Inference | Processing | Decode to result |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    resources = []
    stall = read("results/live-stuck.json")
    stress = read("results/live-4fps.json")
    assert stress["source_fps"] == 4 and stress["fault"] == "stop"
    for title, file, run in [
        ("Single", "live-single", read("results/live-single.json")),
        ("Stall", "live-stuck", stall),
        ("Stress", "live-4fps", stress),
        ("Disconnect", "live", full),
    ]:
        verify_inputs(run)
        resources.append(
            f"| [{title}]({file}.json) | {run['peak_rss_mib']:.2f} | {run['peak_disk_mib']:.2f} |"
        )
        for name, m in run["cameras"].items():
            latency = " | ".join(
                f"{m[k]['p50']:.1f} / {m[k]['p95']:.1f}"
                for k in ("inference_ms", "processing_ms", "decoded_to_result_ms")
            )
            lines.append(
                f"| {title} · {run['source_fps']} | {replay['cameras'][name]['name']} | {run['stretch'][name]:.3f}× | {run['duration']:.2f} | {m['processed']} / {m['decoded']} | {m['dropped']} | {m['fps']:.2f} | {latency} |"
            )
    s = full["summary"]
    quota = full.get("cpu_quota")
    hardware = full["cpu"]
    if quota and quota.split()[0] != "max":
        amount, period = map(float, quota.split())
        hardware += f" with a {amount / period:g}-core CPU quota"
    lines += [
        "",
        f"The market publisher was down for **{s['source_down_s']:.2f} s**. The reader detected loss after {s['detect_s']:.3f} s. A fresh frame arrived {s['reconnect_s']:.2f} s after restart. The flagged gap lasted {s['offline_s']:.2f} s. The waiting area processed **{s['other_frames']} frames** during the interruption.",
        "",
        f"In the separate stall test, the reader detected the silent feed after {stall['summary']['detect_s']:.3f} s. The waiting area processed **{stall['summary']['other_frames']} frames** before the replacement publisher came online.",
        "",
        f"At 4 FPS per camera, the two-stream disconnect drill discarded {drop_summary(stress)}. At {full['source_fps']} FPS it discarded {drop_summary(full)}. These are separate trials on a shared CPU. Other work varied between runs, so the difference cannot be attributed to frame rate alone.",
        "",
        "| Trial | Sampled RSS peak (MiB) | Sampled data peak (MiB) |",
        "|---|---:|---:|",
        *resources,
        "",
        f"{hardware}. {full['backend']}. Each feed was {full['cameras']['door']['frame_size'][0]} × {full['cameras']['door']['frame_size'][1]} pixels with {full['input_size']} × {full['input_size']} model input. {full['warmup_calls']} warm-up calls per run. Local network simulation only. [Boundaries and reproduction](../docs/live.md).",
        "",
        "Recordings by Elekes Andor and by Krisztina Kónya, Ann Katrin Boomers and Anna Sieben, cropped, muted, privacy-filtered and retimed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Sources and credits](../web/CREDITS.txt).",
        "",
    ]
    Path("results/live.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
