"""Offline verification of directional events using only observed, local track boxes."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import hypot
from statistics import median

from .engine import cross, intersects


class Evidence:
    """Raw observations, including tentative starts. Never extrapolate through gaps."""

    def __init__(self):
        self.paths = defaultdict(list)
        self.unverified = {}

    def collect(self, engine, t):
        for tr in engine.tracker.active.values():
            if tr.t == t:
                self.paths[engine.epoch, tr.id].append((t, tr.box))

    def line_time(self, cfg, event):
        """When did the observed anchor last traverse the center of the gate?

        This is a diagnostic only. Never backdate a counter, infer a crossing
        from a forecast, or change which proposals pass verification.
        """
        path = self.paths[event["epoch"], event["track"]]
        i = bisect_left(path, (event["t"],))
        a, b = cfg.line
        sign = 1 if event["kind"] == "entry" else -1

        def anchor(box):
            x, y, r, v, _ = box
            return ((x + r) / 2, y + cfg.anchor * (v - y))

        t, box = path[i]
        q = anchor(box)
        d1 = sign * cross(a, b, q)
        if d1 <= 0:
            return None
        for j in range(i - 1, -1, -1):
            t0, box = path[j]
            p = anchor(box)
            d0 = sign * cross(a, b, p)
            if d0 <= 0:
                if intersects(a, b, p, q):
                    return round(t0 + (t - t0) * (-d0) / (d1 - d0), 6)
                break
            t, q, d1 = t0, p, d0
        return None

    def assess(self, cfg, event):
        path = self.paths[event["epoch"], event["track"]]
        t = event["t"]
        i = bisect_left(path, (t,))
        start = bisect_left(path, (t - 0.5 - 1e-6,))
        stop = bisect_right(path, (t + 0.5 + 1e-6,))
        before, after = path[start:i], path[i:stop]
        a, b = cfg.line
        length = hypot(a[0] - b[0], a[1] - b[1])
        normal_y = abs(b[0] - a[0]) / length
        sign = 1 if event["kind"] == "entry" else -1

        def offset(box):
            x, y, r, v, _ = box
            p = ((x + r) / 2, y + cfg.anchor * (v - y))
            return sign * cross(a, b, p) / length

        # One held frame cannot establish the origin for a return trip.
        # Require a second observation beyond the band. No fixed cooldown.
        previous = self.unverified.get((event["epoch"], event["track"]))
        if previous and previous["proposed"] != event["kind"]:
            j = bisect_right(path, (previous["t"] + 1e-6,))
            if not any(offset(box) < -cfg.deadband for _, box in path[j:i]):
                return "Return after an unconfirmed line excursion"

        # Allow a pause inside the dead band before the transition. After
        # it, most observations must support movement onto the new side.
        if not before or not after or len(before) + len(after) < 4:
            return "Too few observations near the line"
        if (
            median(offset(box) for _, box in before) > cfg.deadband
            or median(offset(box) for _, box in after) <= 0
        ):
            return "Movement reversed near the line"

        # A reappearing foot is unreliable when one step in the vertical
        # direction accounts for a large fraction of the whole visible body.
        # Ignore this test for a vertical gate (only horizontal motion counts).
        left_t, left = before[-1]
        _, right = after[0]
        height = max(left[3] - left[1], right[3] - right[1])
        dt = t - left_t
        dy = (right[1] - left[1]) * (1 - cfg.anchor) + (right[3] - left[3]) * cfg.anchor
        if normal_y * abs(dy) > height * (0.10 + min(dt, 0.15)):
            return "Abrupt vertical jump in the person box"
        return None

    def resolve(self, cfg, history, events):
        """Reconstruct counters and occupancy at the original presentation times."""
        entries = exits = 0
        occupants = cfg.initial if cfg.coverage else None
        result = []
        pending = iter(events)
        event = next(pending, None)
        for frame in history:
            while event and event["t"] <= frame["t"]:
                kind = event["kind"]
                if kind == "gap":
                    occupants = None
                if kind in ("entry", "exit"):
                    key = event["epoch"], event["track"]
                    reason = self.assess(cfg, event)
                    estimate = self.line_time(cfg, event)
                    if estimate is not None:
                        event = dict(event, line_time=estimate)
                        if not reason:
                            event["detail"] = (
                                f"Estimated line time {estimate:.2f} s. Confirmed at {event['t']:.2f} s."
                            )
                    if reason:
                        occupants = None
                        event = dict(
                            event,
                            kind="review",
                            proposed=kind,
                            detail=f"{kind.title()} held for review. {reason}.",
                        )
                        self.unverified[key] = event
                    else:
                        self.unverified.pop(key, None)
                        entries += kind == "entry"
                        exits += kind == "exit"
                        if occupants is not None:
                            occupants += 1 if kind == "entry" else -1
                            if occupants < 0:
                                occupants = None
                                result.append(event)
                                event = dict(
                                    event,
                                    kind="review",
                                    detail="Negative headcount prevented. Reconcile occupancy.",
                                )
                result.append(event)
                event = next(pending, None)
            frame.update(entries=entries, exits=exits, occupancy=occupants)
        return result
