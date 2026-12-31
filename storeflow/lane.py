"""Optional, recorded single-file lane assistance using local optical flow.

Measure coherent movement above a heavily occluded foot line. A pulse has no
identity and never creates a person box, a queue observation or a track ID.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict

import cv2
import numpy as np


def bands(flow, y, height, dt):
    """Signed moving area in two adjacent bands, positive toward image bottom."""
    start = round((y - height) * 240)
    size = round(height * 240 / 3)
    result = []
    for j in range(2):
        u, v = flow[start + j * size : start + (j + 1) * size].transpose(2, 0, 1)
        vertical = (np.abs(v) >= 0.06 * 240 * dt) & (np.abs(v) >= np.abs(u))
        result.append(float(np.mean(np.sign(v) * vertical)))
    return result


class LaneMotion:
    """Keep one small grayscale crop and two scalar samples per interval."""

    def __init__(self, config):
        self.cfg = config
        self.segments = []
        self.previous = None
        self.last = self.target = self.source_time = None
        self.flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        self.flow.setFinestScale(0)

    def add(self, t, image):
        if self.source_time is not None and t <= self.source_time:
            return
        # Check continuity on incoming frames. A 4.5 Hz camera can have
        # sampled intervals over 0.4 s while the source is uninterrupted.
        gap = self.source_time is None or t - self.source_time > 0.400001
        self.source_time = t
        if not gap and t < self.target - 1e-6:
            return
        h, w = image.shape[:2]
        (left, a), (right, b) = sorted(self.cfg.line)
        x0, x1 = round(left * w), round(right * w)
        if x1 - x0 < 32 or h < 120:
            raise ValueError("Use a higher resolution for lane motion")
        strip = cv2.resize(image[:, x0:x1], (112, 240), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
        if gap:
            self.segments.append([])
            self.target = t
        else:
            flow = self.flow.calc(self.previous, gray, None)
            self.segments[-1].append(
                (t, *bands(flow, (a + b) / 2, self.cfg.lane_height, t - self.last))
            )
        self.previous = gray
        self.last = t
        self.target += 0.25


def pulses(segment):
    """Return the second supporting interval in each sustained motion episode."""
    if len(segment) < 6:
        return
    ts, upper, lower = np.asarray(segment).T
    kernel = (0.10, 0.25, 0.30, 0.25, 0.10)
    upper, lower = (
        np.convolve(series, kernel, mode="same") for series in (upper, lower)
    )
    for sign in (-1, 1):
        episode = []
        for i, t in enumerate(ts):
            if sign * upper[i] < 0.05:
                continue
            # Motion up the image reaches the lower band first. Downward
            # motion needs corroboration in the lower band after the upper.
            start, stop = (max(0, i - 3), i + 1) if sign < 0 else (i, i + 4)
            if np.max(sign * lower[start:stop]) < 0.075:
                continue
            if episode and t - episode[-1] > 1.0:
                episode = []
            episode.append(t)
            if len(episode) == 2:
                yield float(t), sign


def assist(cfg, history, events, motion):
    """Leave Guard decisions intact. Count only isolated, supported pulses."""
    if (
        motion is None
        or motion.cfg.line != cfg.line
        or motion.cfg.lane_height != cfg.lane_height
    ):
        raise ValueError("Provide matching lane motion from this recording")
    if not any(motion.segments):
        raise ValueError("Lane assist needs continuous footage at 4 fps or higher")
    by_time = {f["t"]: f for f in history}
    (ax, ay), (bx, by) = cfg.line
    left, right = sorted((ax, bx))
    floor = (ay + by) * 0.5
    support = defaultdict(list)
    for f in history:
        for tr in f["tracks"]:
            x, y, r, v = tr["box"]
            if y <= floor <= v and left <= (x + r) * 0.5 <= right:
                support[f["epoch"]].append(f["t"])
                break
    counts = defaultdict(list)
    for e in events:
        if e["kind"] in ("entry", "exit"):
            counts[e["epoch"]].append(e["t"])
    # Pick one source of counts per uninterrupted segment. Mixing partial
    # tracks with motion votes can count the same person several times at
    # different points in their walk. A silent gate alone proves nothing.
    held = {e["epoch"] for e in events if e.get("proposed") in ("entry", "exit")}
    eligible = held.difference(epoch for epoch, times in counts.items() if times)
    reviews = []
    additional = []
    for segment in motion.segments:
        for t, sign in sorted(pulses(segment)):
            epoch = by_time[t]["epoch"]
            people = support[epoch]
            if bisect_right(people, t + 0.5) == bisect_left(people, t - 0.5):
                continue
            # One obstruction can generate both a confirmed box event and
            # a delayed pulse. The box always wins, in either direction.
            if any(abs(other - t) <= 2 for other in counts[epoch]):
                continue
            kind = "entry" if sign * (bx - ax) > 0 else "exit"
            counts[epoch].append(t)
            if epoch not in eligible:
                reviews.append(
                    dict(
                        t=t,
                        kind="review",
                        epoch=epoch,
                        track=None,
                        source="lane_review",
                        motion_direction=kind,
                        detail=f"Possible {kind} from lane motion. Not counted. Check the video.",
                    )
                )
                continue
            additional.append(
                dict(
                    t=t,
                    kind=kind,
                    epoch=epoch,
                    track=None,
                    source="lane",
                    detail="Lane motion estimate. Two bands moved past an occupied gate. Check the video.",
                )
            )
    if additional or reviews:
        events.extend(reviews)
        events.extend(additional)
        events.sort(key=lambda e: e["t"])
        i = entries = exits = 0
        for f in history:
            while i < len(additional) and additional[i]["t"] <= f["t"]:
                entries += additional[i]["kind"] == "entry"
                exits += additional[i]["kind"] == "exit"
                i += 1
            f["entries"] += entries
            f["exits"] += exits
            if i:
                f["occupancy"] = None
    return len(additional)
