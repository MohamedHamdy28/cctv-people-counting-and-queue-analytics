"""Independent RTSP/TCP readers. One pending image per camera, never an unbounded FIFO."""

from collections import deque
from dataclasses import dataclass
from hashlib import sha256
import threading
from time import monotonic
from urllib.parse import urlsplit

import av
import numpy as np


STALE_S = 0.8


def authorized_url(value):
    """Only used with operator-provided environment variables or the local simulator."""
    try:
        parts = urlsplit(value)
        if (
            parts.scheme == "rtsp"
            and parts.hostname
            and not parts.fragment
            and not any(ord(c) <= 32 for c in value)
            and (parts.port is None or 0 < parts.port <= 65535)
        ):
            return value
    except ValueError:
        pass
    raise ValueError(
        "Set an authorized RTSP/TCP source in each requested camera variable"
    )


class Deduplicator:
    """Ignore old PTS and exact pixel repeats from the previous connection."""

    def __init__(self):
        self.recent = deque(maxlen=256)
        self.reset()

    def reset(self):
        self.last_pts = None
        self.before_restart = set(self.recent)

    def accept(self, pts, bgr):
        if pts is None or (self.last_pts is not None and pts <= self.last_pts):
            return False
        self.last_pts = pts
        signature = sha256(memoryview(bgr).cast("B")).digest()
        if signature in self.before_restart:
            return False
        self.recent.append(signature)
        return True


@dataclass
class Frame:
    t: float
    connection: int
    image: np.ndarray


class Reader:
    def __init__(self, url, done):
        self.url = authorized_url(url)
        self.done = done
        self.condition = threading.Condition()
        self.pending = None
        self.state = "reconnecting"
        self.changed = monotonic()
        self.decoded = self.dropped = self.duplicates = self.connections = 0
        self.guard = Deduplicator()

    def discard(self):
        if self.pending is not None:
            self.dropped += 1
            self.pending = None

    def offer(self, t, pts, bgr):
        accepted = self.guard.accept(pts, bgr)
        with self.condition:
            self.decoded += 1
            if not accepted:
                self.duplicates += 1
                self.dropped += 1
                return False
            self.discard()
            self.pending = Frame(t, self.connections, bgr)
            self.state = "online"
            self.changed = t
            self.condition.notify()
        return True

    def disconnect(self, state):
        with self.condition:
            self.discard()
            self.state, self.changed = state, monotonic()
            self.condition.notify()

    def take(self):
        with self.condition:
            if self.pending is None:
                self.condition.wait(0.05)
            frame, self.pending = self.pending, None
            if frame is not None and monotonic() - frame.t > STALE_S:
                self.dropped += 1
                return None, "stale", monotonic()
            if monotonic() - self.changed > STALE_S and self.state == "online":
                return None, "stale", self.changed + STALE_S
            return frame, self.state, self.changed

    def run(self):
        delay = 0.25
        opts = {
            "rtsp_transport": "tcp",
            "analyzeduration": "100000",
            "probesize": "6000",
            "flags": "low_delay",
            "protocol_whitelist": "rtsp,tcp,rtp",
        }
        while not self.done.is_set():
            self.disconnect("reconnecting")
            self.guard.reset()
            try:
                with av.open(self.url, timeout=(2.0, 1.0), options=opts) as source:
                    self.connections += 1
                    stream = source.streams.video[0]
                    stream.thread_count = 1
                    last = monotonic()
                    for packet in source.demux(stream):
                        # Never flush old decoder frames on EOF or timeout.
                        if packet.size == 0:
                            break
                        for frame in packet.decode():
                            if self.done.is_set():
                                return
                            if frame.width * frame.height > 3840 * 2160:
                                raise ValueError("Frame too large")
                            bgr = np.ascontiguousarray(frame.to_ndarray(format="bgr24"))
                            now = monotonic()
                            if now - last > STALE_S:
                                # Drain by reconnecting, never resume from stale backlog.
                                raise TimeoutError("Frame arrived after the deadline")
                            if self.offer(now, frame.pts, bgr):
                                delay, last = 0.25, now
            except (av.FFmpegError, OSError, IndexError, ValueError):
                # Exceptions and decoder logs may contain source credentials.
                pass
            self.disconnect("offline")
            self.done.wait(delay)
            delay = min(1.5, 2 * delay)
