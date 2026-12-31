"""Run paired tracker configurations against one immutable set of YOLOX detections."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
from typing import Literal
from uuid import uuid4

import cv2
import numpy as np
from pydantic import BaseModel, Field

from .detector import Detector, SHA256
from .engine import Config
from .evaluate import match
from .pipeline import (
    OUT,
    Video,
    annotate,
    dump,
    frames,
    read,
    replay,
    MINT,
    NAVY,
    WHITE,
)

TOLERANCE = 1.0


class Crossing(BaseModel):
    kind: Literal["entry", "exit"]
    t: float = Field(ge=0, le=180, allow_inf_nan=False, strict=True)


class Reference(BaseModel):
    crossings: list[Crossing] = Field(max_length=2000)
    camera: str | None = None
    line: list[list[float]] | None = None


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def score(events, truth):
    predicted = [e for e in events if e["kind"] in ("entry", "exit")]
    counts = {k: sum(e["kind"] == k for e in predicted) for k in ("entry", "exit")}
    if truth is None:
        return {"predicted": counts, "metrics": None}
    if len(predicted) * len(truth) > 4_000_000:
        raise ValueError("Too many events for a single comparison. Use a shorter clip.")
    expected = {k: sum(e["kind"] == k for e in truth) for k in counts}
    result = match(truth, predicted, TOLERANCE)
    p, r, tp = len(predicted), len(truth), result["tp"]
    result.update(
        expected=expected,
        absolute_error={k: abs(expected[k] - counts[k]) for k in counts},
        precision=tp / p if p else None,
        recall=tp / r if r else None,
        f1=2 * tp / (p + r) if p + r else None,
    )
    return {"predicted": counts, "metrics": result}


def render(source, output, configs, histories, fps):
    """Both panes use the same decoded frame and clip-relative presentation timestamp."""
    with ExitStack() as stack:
        writer = Video(stack, output, 1920, 720, fps)
        for (t, image, _, _), first, second in zip(
            frames(source), *histories, strict=True
        ):
            if first["t"] != t or second["t"] != t:
                raise ValueError("Source timestamps changed during diagnosis.")
            panel = np.full((720, 1920, 3), NAVY, np.uint8)
            h, w = image.shape[:2]
            scale = min(952 / w, 540 / h)
            w, h = max(2, round(w * scale)), max(2, round(h * scale))
            resized = cv2.resize(image, (w, h), interpolation=cv2.INTER_AREA)
            for i, (frame, (label, cfg)) in enumerate(
                zip((first, second), configs.items(), strict=True)
            ):
                x, y = 960 * i + (960 - w) // 2, (720 - h) // 2
                panel[y : y + h, x : x + w] = annotate(resized, frame, cfg)
                heading = f"{label.upper()}    /    Association IoU {cfg.iou:g}"
                counts = f"IN  {frame['entries']}      OUT  {frame['exits']}      VISIBLE  {frame['visible']}"
                for caption, top, color in [
                    (heading, 58, MINT if i else WHITE),
                    (counts, 685, WHITE),
                ]:
                    cv2.putText(
                        panel,
                        caption,
                        (960 * i + 30, top),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.85,
                        color,
                        2,
                        cv2.LINE_AA,
                    )
            mode = "SYNTHETIC" if configs["adjusted"].synthetic else "RECORDING"
            cv2.putText(
                panel,
                f"{mode}   {t:.2f} s",
                (1570, 685),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.78,
                MINT,
                2,
                cv2.LINE_AA,
            )
            writer.push(t, panel)


def diagnose(source, config, baseline=0.45, reference=None):
    adjusted = Config.model_validate(read(config))
    if adjusted.crowd or adjusted.detail or adjusted.steady or adjusted.guard:
        raise ValueError("The IoU-only diagnosis requires the standard profile.")
    original = Config.model_validate({**adjusted.model_dump(), "iou": baseline})
    if adjusted.iou == original.iou:
        raise ValueError("Choose a baseline IoU different from the configured IoU.")
    configs = {"baseline": original, "adjusted": adjusted}
    rows = []
    detector = None
    for t, image, fps, duration in frames(source):
        if duration > 180 or t >= 180:
            raise ValueError("Diagnosis accepts clips of at most three minutes.")
        if detector is None:
            detector = Detector(adjusted)
            digest = fingerprint(source)
            h, w = image.shape[:2]
        if image.shape[:2] != (h, w):
            raise ValueError("Use a fixed-resolution recording.")
        rows.append((t, detector(image)))
    duration = duration or rows[-1][0] + 1 / fps
    if duration > 180.000001:
        raise ValueError("Diagnosis accepts clips of at most three minutes.")
    uid = uuid4().hex[:16]
    pair = {
        key: replay(f"{uid}-{key}", cfg, rows, w, h, fps, duration, "comparison.mp4")
        for key, cfg in configs.items()
    }
    # References are read only after detection and both tracking runs are finished.
    truth = None
    if reference is not None:
        labels = Reference.model_validate(read(reference))
        if labels.camera is not None and labels.camera != adjusted.id:
            raise ValueError("Reference camera differs from configuration.")
        if (
            labels.line is not None
            and labels.line != adjusted.model_dump(mode="json")["line"]
        ):
            raise ValueError("Reference line differs from configuration.")
        truth = [e.model_dump() for e in labels.crossings]
        if any(e["t"] > duration for e in truth):
            raise ValueError("Reference timestamps exceed clip duration.")
    report = dict(
        id=uid,
        source_sha256=digest,
        model_sha256=SHA256,
        camera=adjusted.id,
        synthetic=adjusted.synthetic,
        frames=len(rows),
        duration=duration,
        reference=truth,
        scored=truth is not None,
        tolerance_s=TOLERANCE,
        results={
            key: dict(
                **score(run["events"], truth),
                events=run["events"],
                missing_s=run["summary"]["missing_s"],
            )
            for key, run in pair.items()
        },
    )
    directory = OUT / uid
    directory.mkdir(parents=True, mode=0o700)
    temp = directory / "comparison.partial.mp4"
    render(source, temp, configs, [run["frames"] for run in pair.values()], fps)
    if fingerprint(source) != digest:
        raise ValueError("Recording changed during diagnosis. Discard partial video.")
    temp.replace(directory / "comparison.mp4")
    for key, cfg in configs.items():
        dump(directory / f"{key}.json", cfg.model_dump(mode="json"))
    dump(directory / "diff.json", {"iou": [original.iou, adjusted.iou]})
    dump(directory / "diagnosis.json", report)
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--config", required=True, type=Path, help="Adjusted camera configuration"
    )
    parser.add_argument(
        "--baseline", type=float, default=0.45, help="Baseline tracker IoU gate"
    )
    parser.add_argument(
        "--reference", type=Path, help="Optional independent crossing annotations"
    )
    args = parser.parse_args()
    try:
        directory = diagnose(**vars(args))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(directory)
    for variant, data in read(directory / "diagnosis.json")["results"].items():
        errors = data["metrics"]
        outcome = (
            f"{errors['missed']} missed, {errors['duplicates']} duplicates, {errors['false']} false"
            if errors
            else "unscored"
        )
        print(f"{variant}: {data['predicted']} ({outcome})")


if __name__ == "__main__":
    main()
