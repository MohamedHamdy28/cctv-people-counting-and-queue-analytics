"""Public control for lane assistance, using the same masked frames and detections."""

from pathlib import Path

import cv2

from .benchmark import detect
from .engine import Config
from .evaluate import match, measure, source
from .lane import LaneMotion
from .pipeline import dump, frames, read, replay

DEST = Path("results/lane")


def evaluate(camera, names):
    run = detect(camera, True)
    inputs = run["artifact"]
    samples = inputs["rows"]
    signals = {}
    for name in names:
        config = Config(**read(f"configs/{name}.json"))
        signals[name] = LaneMotion(config)
    for (t, im, *_), (ts, _) in zip(frames(source(camera)), samples, strict=True):
        if t != ts:
            raise ValueError("Mismatched presentation time in public detection cache")
        for motion in signals.values():
            if motion.cfg.lane_height is not None:
                motion.add(t, im)
    DEST.mkdir(exist_ok=True)
    summary = {}
    for name, motion in signals.items():
        ref = read(f"fixtures/{name}.json")
        cfg = motion.cfg
        if any(ref[k] != cfg.model_dump(mode="json")[k] for k in ("line", "zone")):
            raise ValueError("Check the reference calibration")
        summary[name] = {}
        for profile in ("guard", "lane") if cfg.lane_height else ("guard",):
            active = profile == "lane"
            config = cfg if active else cfg.model_copy(update={"lane_height": None})
            data = replay(
                name,
                config,
                **inputs,
                video=str(source(camera)),
                motion=motion if active else None,
            )
            metrics = measure(data, ref)
            metrics.update(
                held=data["summary"]["held"],
                added=data["summary"].get("lane_estimates", 0),
            )
            if active:
                # Reconstruct the rejected additive policy for this public
                # control by counting every eligible motion flag as well.
                pred = [e for e in data["events"] if e["kind"] in ("entry", "exit")]
                pred.extend(
                    dict(e, kind=e["motion_direction"])
                    for e in data["events"]
                    if e.get("source") == "lane_review"
                )
                naive = match(ref["crossings"], pred)
                metrics.update(
                    review_only=data["summary"]["lane_reviews"],
                    additive_matches=naive["tp"],
                    additive_extras=naive["duplicates"] + naive["false"],
                )
            summary[name][profile] = metrics
            if not (name == "forecourt" and active):
                data.pop("frames")
            data.update(sha256=run["sha256"], metrics=metrics)
            dump(DEST / f"{name}-{profile}.json", data)
            print(
                name,
                profile,
                metrics["tp"],
                "matched",
                metrics["false"] + metrics["duplicates"],
                "extra",
                metrics["added"],
                "motion estimates",
                flush=True,
            )
    return summary


def main():
    cv2.setNumThreads(1)
    summary = evaluate("high", ["high-left", "high-right"])
    summary.update(evaluate("forecourt", ["forecourt", "pavement"]))
    dump(DEST / "public.json", summary)


if __name__ == "__main__":
    main()
