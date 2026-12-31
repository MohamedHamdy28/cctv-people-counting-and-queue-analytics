"""Compare Crowd, Guard and optional lane assistance on one local recording. Print aggregate JSON only."""

import argparse
from bisect import bisect_left, bisect_right
from math import hypot
import json
from pathlib import Path

from pydantic import ValidationError

from .detector import Detector
from .engine import Config
from .evaluate import measure
from .pipeline import frames, read, replay
from .review import Reference
from .lane import LaneMotion


def unsupported_windows(config, rows, crossings):
    """Count label windows with no raw approach followed by a departure.

    The two boxes need not belong to the same person. A positive observation
    therefore cannot establish tracking quality or prove a crossing.
    """
    (ax, ay), (bx, by) = config.line
    dx, dy = bx - ax, by - ay
    length = hypot(dx, dy)
    sides = {-1: [], 1: []}
    for t, detections in rows:
        for x, y, r, v, score in detections:
            if score < config.low:
                continue
            u = (x + r) * 0.5 - ax
            w = y + config.anchor * (v - y) - ay
            if not 0 <= u * dx + w * dy <= length * length:
                continue
            distance = (dx * w - dy * u) / length
            if abs(distance) > config.deadband:
                sides[1 if distance > 0 else -1].append(t)

    missing = 0
    for event in crossings:
        sign = 1 if event.kind == "entry" else -1
        approach, departure = sides[-sign], sides[sign]
        first = bisect_left(approach, event.t - 1)
        last = bisect_right(departure, event.t + 1) - 1
        if first == len(approach) or last < 0 or approach[first] >= departure[last]:
            missing += 1
    return missing


def verify(source, config, reference, detector=None):
    base = Config.model_validate_json(Path(config).read_bytes())
    if base.low != 0.08 or base.scale != 416:
        raise ValueError("Use the v1.1 detector settings (low 0.08, scale 416).")
    crowd = base.model_copy(
        update=dict(
            detail=True, crowd=True, steady=False, guard=False, lane_height=None
        )
    )
    if detector is None:
        detector = Detector(crowd)
    motion = LaneMotion(base) if base.lane_height is not None else None
    rows = []
    for t, image, fps, duration in frames(Path(source).resolve()):
        if motion is not None:
            motion.add(t, image)
        rows.append((t, detector(image)))
    h, w = image.shape[:2]
    duration = round(max(duration, rows[-1][0] + 1 / fps), 6)

    # No label file is opened until detection has finished. Both passes use
    # the same timestamped boxes and calibration, including the arrow order.
    raw = read(reference)
    labels = Reference.model_validate(raw)
    geometry = crowd.model_dump(mode="json")
    if raw.get("camera", crowd.id) != crowd.id or any(
        raw.get(k) != geometry[k] for k in ("line", "zone")
    ):
        raise ValueError(
            "Reference camera, line and zone must match the configuration."
        )
    if labels.crossings is None or any(e.t >= duration for e in labels.crossings):
        raise ValueError("Provide a crossings list with times inside the recording.")
    missing = unsupported_windows(crowd, rows, labels.crossings)
    scores = {}
    for name in ("crowd", "guard", "lane") if motion else ("crowd", "guard"):
        cfg = crowd.model_copy(
            update={
                "guard": name != "crowd",
                "lane_height": base.lane_height if name == "lane" else None,
            }
        )
        run = replay(
            "local",
            cfg,
            rows,
            w,
            h,
            fps,
            duration,
            "",
            motion=motion if name == "lane" else None,
        )
        metrics = measure(run, labels.model_dump())
        metrics.pop("errors")
        metrics["held"] = run["summary"].get("held", 0)
        metrics["unsupported_windows"] = missing
        if name == "lane":
            metrics["lane_estimates"] = run["summary"]["lane_estimates"]
            metrics["lane_reviews"] = run["summary"]["lane_reviews"]
        scores[name] = metrics
        del run
    return scores


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Install YOLOX-M with make crowd-model first. No upload, detection cache or saved media.",
    )
    parser.add_argument("source", type=Path, help="Local MP4 with whole-second frames")
    parser.add_argument("--config", required=True, type=Path, help="Camera JSON")
    parser.add_argument(
        "--reference",
        required=True,
        type=Path,
        help="Fixture JSON with matching line and zone, crossings and one queue count per full second starting at zero",
    )
    args = parser.parse_args(argv)
    try:
        result = verify(args.source, args.config, args.reference)
    except (OSError, UnicodeError, ValidationError, json.JSONDecodeError):
        parser.error("Check the local MP4, configuration and reference JSON.")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
