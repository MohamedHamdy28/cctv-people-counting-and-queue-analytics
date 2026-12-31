"""Motion-gated short tracklets for recorded video, without appearance features."""

from math import hypot, log

import numpy as np
from scipy.optimize import linear_sum_assignment

from .engine import Track, Tracker, cross, iou

REJECT = 10000.0


def distance(track, t, box, gate):
    """Prefer overlap but allow displaced small boxes after a brief occlusion."""
    pred = track.predict(t)
    overlap = iou(pred, box)
    w, h = (max(1e-6, pred[i + 2] - pred[i]) for i in (0, 1))
    u, v = (max(1e-6, box[i + 2] - box[i]) for i in (0, 1))
    dx = (box[0] + box[2] - pred[0] - pred[2]) / (u + w)
    dy = (box[1] + box[3] - pred[1] - pred[3]) / (v + h)
    shift = hypot(dx, dy)
    resize = abs(log(h / v)) + 0.5 * abs(log(w / u))
    radius = 0.48 + 0.075 * min(track.missed, 6)
    if overlap < gate and (shift > radius or resize > 0.85):
        return REJECT
    # Reject long-range pairings in preference to continuing a closer track.
    return (1 - overlap) + 0.42 * shift + 0.24 * resize + 0.045 * track.missed


class CrowdTracker(Tracker):
    """Match established tracks first, then tentative seeds to leftover detections."""

    def update(self, t, dets):
        cfg = self.cfg
        candidates = []
        for d in sorted(dets, key=lambda b: -b[4]):
            if d[4] >= cfg.low and all(iou(d, c) < 0.85 for c in candidates):
                candidates.append(d)
        used = set()
        available = list(self.active.values())
        for confirmed in (True, False):
            for high in (True, False):
                pool = [
                    tr for tr in available if tr.t != t and tr.confirmed == confirmed
                ]
                indices = [
                    i
                    for i, d in enumerate(candidates)
                    if i not in used and (d[4] >= cfg.confidence) == high
                ]
                if not pool or not indices:
                    continue
                costs = np.array(
                    [
                        [distance(tr, t, candidates[j], cfg.iou) for j in indices]
                        for tr in pool
                    ]
                )
                # The dummy columns allow a poor match to lose to a short gap.
                skip = np.full((len(pool), len(pool)), 1.35 if confirmed else 0.95)
                for i, k in zip(*linear_sum_assignment(np.column_stack((costs, skip)))):
                    if k >= len(indices):
                        continue
                    j = indices[k]
                    tr = pool[i]
                    d = candidates[j]
                    tr.update(t, d)
                    tr.best = max(tr.best, d[4])
                    tr.confirmed = tr.best >= cfg.confidence or (
                        tr.hits >= 3 and tr.best >= 0.65 * cfg.confidence
                    )
                    used.add(j)
        expired = []
        for tr in available:
            if tr.t == t:
                continue
            tr.missed += 1
            tr.pending = None
            if tr.missing_since is None:
                tr.missing_since = t
            if t - tr.missing_since >= cfg.exit_s - 1e-7:
                tr.queued = False
            if tr.missed > (cfg.max_missed if tr.confirmed else min(cfg.max_missed, 2)):
                expired.append(self.active.pop(tr.id))
        a, b = cfg.line
        for j, d in enumerate(candidates):
            if j in used:
                continue
            self.serial += 1
            tr = Track(self.serial, d, t, best=d[4], confirmed=d[4] >= cfg.confidence)
            # Remember pre-confirmation side, but never emit from a prediction.
            x, y, r, v, _ = d
            p = ((x + r) / 2, y + cfg.anchor * (v - y))
            offset = cross(a, b, p) / hypot(a[0] - b[0], a[1] - b[1])
            if not cfg.steady and abs(offset) > cfg.deadband:
                tr.side, tr.point = (1 if offset > 0 else -1), p
            self.active[tr.id] = tr
        return (
            [tr for tr in self.active.values() if tr.confirmed],
            [tr for tr in expired if tr.confirmed],
        )
