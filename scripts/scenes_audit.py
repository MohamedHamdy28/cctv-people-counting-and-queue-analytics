"""Recreate a small visual check on the source pixels. Run from the repo root."""

import json
from pathlib import Path

import cv2
import numpy as np


def contact_sheet(name, times):
    """Display only the configured measurement regions and time, hiding counts."""
    geometry = json.loads(Path(f"fixtures/{name}.json").read_text())
    capture = cv2.VideoCapture(f"web/sample/{name}.mp4")
    if not capture.isOpened():
        raise RuntimeError(f"Unable to open {name}")
    frames = []
    try:
        for t in times:
            capture.set(
                cv2.CAP_PROP_POS_FRAMES, round(t * capture.get(cv2.CAP_PROP_FPS))
            )
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"Cannot decode {name} at {t:.1f} s")
            for key, closed, color in (
                ("zone", True, (40, 255, 208)),
                ("line", False, (252, 110, 66)),
            ):
                points = np.rint(np.array(geometry[key]) * frame.shape[1::-1]).astype(
                    np.int32
                )
                cv2.polylines(frame, [points], closed, color, 2, cv2.LINE_AA)
            cv2.rectangle(frame, (0, 0), (132, 54), (39, 31, 8), -1)
            cv2.putText(
                frame,
                f"{t:.1f} s",
                (12, 38),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (198, 235, 123),
                2,
                cv2.LINE_AA,
            )
            frames.append(frame)
    finally:
        capture.release()
    if not frames:
        raise ValueError("Include at least one audit time")
    if len(frames) % 2:
        frames.append(np.zeros_like(frames[-1]))
    return np.vstack([np.hstack(frames[i : i + 2]) for i in range(0, len(frames), 2)])


if __name__ == "__main__":
    output = Path("outputs")
    output.mkdir(exist_ok=True)
    audit = json.loads(Path("fixtures/audit.json").read_text())
    for scene in ("door", "queue"):
        image = contact_sheet(scene, [r["t"] for r in audit[scene]])
        target = output / f"{scene}-review.jpg"
        if not cv2.imwrite(str(target), image):
            raise RuntimeError(f"Could not save {target}")
        print(target)
