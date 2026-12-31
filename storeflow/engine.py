"""Frame-local association and per-camera temporal rules. All coordinates are normalized."""

from dataclasses import dataclass
from math import hypot
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.optimize import linear_sum_assignment

Unit = Annotated[float, Field(ge=0, le=1)]
Point = tuple[Unit, Unit]


def cross(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def intersects(a, b, c, d):
    for k in (0, 1):
        if max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k]):
            return False
    return cross(a, b, c) * cross(a, b, d) <= 0 and cross(c, d, a) * cross(c, d, b) <= 0


def edges(poly):
    return list(zip(poly, poly[1:] + poly[:1]))


def inside(poly, p):
    x, y = p
    return (
        sum(
            (a[1] > y) != (b[1] > y)
            and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
            for a, b in edges(poly)
        )
        % 2
        == 1
    )


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")
    name: str = Field(min_length=1, max_length=96, pattern=r"^[^\x00-\x1f]+$")
    line: tuple[Point, Point]
    zone: list[Point] = Field(min_length=3, max_length=32)
    threshold: int = Field(default=3, ge=1, le=1000)
    hold: float = Field(default=2.0, ge=0, le=3600)
    initial: int | None = Field(default=None, ge=0)
    coverage: bool = False
    max_missed: int = Field(default=6, ge=0, le=90)
    confirm: int = Field(default=2, ge=1, le=30)
    confidence: Unit = 0.3
    low: Unit = 0.08
    scale: int = Field(default=416, ge=128, le=416)
    iou: float = Field(default=0.30, gt=0, le=1)
    anchor: Unit = 1.0
    deadband: float = Field(default=0.012, ge=0, le=0.15)
    enter_s: float = Field(default=0.3, ge=0, le=60)
    exit_s: float = Field(default=0.4, ge=0, le=60)
    synthetic: bool = False
    detail: bool = Field(default=False, exclude_if=lambda v: not v)
    crowd: bool = Field(default=False, exclude_if=lambda v: not v)
    guard: bool = Field(default=False, exclude_if=lambda v: not v)
    steady: bool = Field(default=False, exclude_if=lambda v: not v)
    lane_height: float | None = Field(
        default=None,
        ge=0.12,
        le=0.6,
        exclude_if=lambda v: v is None,
        description="Single-file lane only. Fraction of frame height from floor line to upper motion band.",
    )

    @model_validator(mode="after")
    def valid(self):
        if self.guard and self.steady:
            raise ValueError("Choose either Guard or Steady")
        a, b = self.line
        if hypot(a[0] - b[0], a[1] - b[1]) < 0.02:
            raise ValueError("Line too short")
        if self.lane_height is not None:
            if not self.guard or self.anchor != 1:
                raise ValueError("Lane assist needs Guard and a foot anchor")
            if (
                abs(a[1] - b[1]) > 0.02
                or not 0.1 <= abs(a[0] - b[0]) <= 0.4
                or min(a[1], b[1]) < self.lane_height
            ):
                raise ValueError(
                    "Use a level single-file gate spanning 10–40% of the frame with room above it"
                )
        if self.low > self.confidence:
            raise ValueError("Low threshold exceeds confirmation threshold")
        e = edges(self.zone)
        if (
            len(set(self.zone)) != len(e)
            or abs(sum(cross((0, 0), a, b) for a, b in e)) < 0.0002
        ):
            raise ValueError("Degenerate zone")
        for i, (a, b) in enumerate(e):
            for j, (c, d) in enumerate(e):
                if i + 1 < j and (i, j) != (0, len(e) - 1) and intersects(a, b, c, d):
                    raise ValueError("Zone must not cross itself")
        return self


def iou(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    return overlap / max(
        1e-10, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - overlap
    )


@dataclass
class Track:
    id: int
    box: tuple
    t: float
    velocity: tuple = (0.0, 0.0)
    hits: int = 1
    missed: int = 0
    side: int = 0
    point: tuple | None = None
    queued: bool = False
    pending: float | None = None
    missing_since: float | None = None
    confirmed: bool = True
    best: float = 0.0
    evidence_side: int = 0
    evidence_start: float = 0.0
    evidence_hits: int = 0
    evidence_last: float = -1.0

    def predict(self, t):
        # Limit extrapolation as the observation gets older.
        return tuple(
            x + v * min(0.8, t - self.t)
            for x, v in zip(self.box[:4], self.velocity * 2)
        )

    def update(self, t, box):
        v = tuple(
            ((box[k] + box[k + 2]) - (self.box[k] + self.box[k + 2]))
            / (2 * max(t - self.t, 0.01))
            for k in (0, 1)
        )
        self.velocity = tuple(0.55 * x + 0.45 * y for x, y in zip(self.velocity, v))
        self.t, self.box = t, box
        self.hits += 1
        self.missed = 0
        self.missing_since = None


class Tracker:
    """Two-pass association. Lower scores can continue tracks but never create them."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.active = {}
        self.serial = 0

    def update(self, t, dets):
        candidates = []
        for d in sorted(dets, key=lambda x: -x[4]):
            if d[4] >= self.cfg.low and all(iou(d, c) < 0.85 for c in candidates):
                candidates.append(d)
        available = list(self.active.values())
        births = []
        for high in (True, False):
            group = [d for d in candidates if (d[4] >= self.cfg.confidence) == high]
            used = set()
            if group and available:
                cost = np.array(
                    [[1 - iou(tr.predict(t), d) for d in group] for tr in available]
                )
                cost[cost > 1 - self.cfg.iou] = 10000
                for i, j in zip(*linear_sum_assignment(cost)):
                    if cost[i, j] < 10000:
                        available[i].update(t, group[j])
                        used.add(j)
                available = [tr for tr in available if tr.t != t]
            if high:
                births = [d for j, d in enumerate(group) if j not in used]
        expired = []
        for tr in available:
            tr.missed += 1
            tr.pending = None
            if tr.missing_since is None:
                tr.missing_since = t
            if t - tr.missing_since >= self.cfg.exit_s - 1e-7:
                tr.queued = False
            if tr.missed > self.cfg.max_missed:
                expired.append(self.active.pop(tr.id))
        for d in births:
            self.serial += 1
            self.active[self.serial] = Track(self.serial, d, t)
        return list(self.active.values()), expired


class Engine:
    def __init__(self, cfg, tracker=None):
        self.cfg = cfg
        if cfg.guard:
            raise ValueError("Guard needs recorded replay with future observations")
        if tracker is None and cfg.crowd:
            from .crowd import CrowdTracker

            tracker = CrowdTracker(cfg)
        self.tracker = tracker or Tracker(cfg)
        self.entries = self.exits = self.peak = self.epoch = 0
        self.above = self.peak_t = 0.0
        self.occupancy = cfg.initial if cfg.coverage else None
        self.events = []
        self.since = self.last = self.previous = None
        self.alert = self.offline = False

    def emit(self, t, kind, detail, track=None):
        self.events.append(
            dict(t=t, kind=kind, track=track, detail=detail, epoch=self.epoch)
        )

    def gap(self, t):
        if self.offline:
            return
        self.emit(t, "gap", "No evidence during interruption. Occupancy unknown.")
        if self.alert:
            self.emit(t, "clear", "Interrupted by signal loss. End uncertain.")
        self.offline = True
        self.tracker.active.clear()
        self.last = self.since = self.occupancy = None
        self.alert = False

    def recover(self, t):
        if not self.offline:
            return
        self.offline = False
        self.epoch += 1
        self.emit(
            t,
            "recovery",
            "New track epoch. Reconcile headcount before using occupancy."
            if self.cfg.coverage
            else "New track epoch. Partial coverage leaves occupancy unknown.",
        )

    def correct(self, t, count):
        if self.offline or not self.cfg.coverage or type(count) is not int or count < 0:
            raise ValueError(
                "Reconciliation requires coverage and a valid observed count"
            )
        self.occupancy = count
        self.emit(t, "correction", f"Observed headcount set to {count}")

    def observe(self, t, tr):
        c = self.cfg
        a, b = c.line
        x, y, r, v, s = tr.box
        p = ((x + r) / 2, y + c.anchor * (v - y))
        length = hypot(a[0] - b[0], a[1] - b[1])
        dist = cross(a, b, p) / length
        if c.steady:
            # Large, close boxes can jump many pixels when legs are hidden.
            # Demand displacement normal to the line in proportion to box size.
            projected = (
                abs(b[1] - a[1]) * (r - x) + abs(b[0] - a[0]) * (v - y)
            ) / length
            band = max(c.deadband, 0.04 * projected)
            side = (1 if dist > 0 else -1) if abs(dist) > band else 0
            if side != tr.evidence_side or t - tr.evidence_last > 0.4:
                tr.evidence_start, tr.evidence_hits = t, 0
            tr.evidence_side, tr.evidence_last = side, t
            tr.evidence_hits += 1
            # Require 0.2 seconds of approach and departure on observed frames.
            stable = (
                side and tr.evidence_hits >= 3 and t - tr.evidence_start >= 0.20 - 1e-7
            )
        else:
            stable = abs(dist) > c.deadband
        if stable:
            side = 1 if dist > 0 else -1
            if tr.side == -side and intersects(a, b, tr.point, p):
                if side == 1:
                    self.entries += 1
                else:
                    self.exits += 1
                self.emit(
                    t,
                    "entry" if side == 1 else "exit",
                    "Confirmed line transition",
                    tr.id,
                )
                if self.occupancy is not None:
                    self.occupancy += side
                    if self.occupancy < 0:
                        self.occupancy = None
                        self.emit(
                            t,
                            "review",
                            "Negative headcount prevented. Reconcile occupancy.",
                            tr.id,
                        )
            tr.side, tr.point = side, p
        # Clipped bottom and right anchors belong to the last visible pixel.
        anchor = tuple(min(z, 1 - 1e-10) for z in p) if c.crowd else p
        current = inside(c.zone, anchor)
        if current == tr.queued:
            tr.pending = None
        else:
            if tr.pending is None:
                tr.pending = t
            if t - tr.pending >= (c.enter_s if current else c.exit_s) - 1e-7:
                tr.queued = current
                tr.pending = None
        return dict(
            id=tr.id,
            box=[round(float(z), 5) for z in tr.box[:4]],
            score=round(float(s), 4),
            queued=tr.queued,
        )

    def step(self, t, boxes):
        if self.offline:
            raise ValueError("Recover the camera before accepting frames")
        if self.last is not None and t <= self.last:
            return self.previous
        c = self.cfg
        active, expired = self.tracker.update(t, boxes)
        for tr in expired:
            if tr.hits >= c.confirm:
                x, y, r, v, _ = tr.box
                p = ((x + r) / 2, y + c.anchor * (v - y))
                a, b = c.line
                if abs(cross(a, b, p)) < 0.065 * hypot(
                    b[0] - a[0], b[1] - a[1]
                ) and all(
                    min(a[i], b[i]) - 0.065 <= p[i] <= max(a[i], b[i]) + 0.065
                    for i in (0, 1)
                ):
                    self.emit(
                        t,
                        "review",
                        "Track lost near line. Check for a missed passage.",
                        tr.id,
                    )
        seen = [
            self.observe(t, tr)
            for tr in active
            if not tr.missed and tr.hits >= c.confirm
        ]
        q = sum(tr.queued for tr in active)
        if q > self.peak:
            self.peak, self.peak_t = q, t
        if self.since is not None:
            self.above += t - self.last
        if q >= c.threshold:
            if self.since is None:
                self.since = t
            if not self.alert and t - self.since >= c.hold - 1e-7:
                self.alert = True
                self.emit(
                    t, "alert", f"{q} in zone. Threshold held since {self.since:.2f}s."
                )
        else:
            if self.alert:
                self.emit(t, "clear", "Zone below threshold")
            self.since = None
            self.alert = False
        self.last = t
        self.previous = dict(
            t=t,
            tracks=seen,
            entries=self.entries,
            exits=self.exits,
            visible=len(seen),
            occupancy=self.occupancy,
            queue=q,
            peak=self.peak,
            peak_t=self.peak_t,
            above=round(self.above, 4),
            alert=self.alert,
            epoch=self.epoch,
            state="online",
        )
        return self.previous
