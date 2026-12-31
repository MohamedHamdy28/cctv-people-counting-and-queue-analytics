"""Loopback-only failure drill. No external feed, system service, or global PID lookup."""

from __future__ import annotations

import hashlib
import math
import os
import platform
import signal
import socket
import subprocess
import tarfile
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


VERSION = "v1.15.6"
STREAM_FPS = 3
KEYFRAME_INTERVAL = 2
# Digests published with https://github.com/bluenviron/mediamtx/releases/tag/v1.15.6
DIGESTS = {
    "linux_amd64": "3993d26c45b65cf337d5baf400e0e68e2f14689bcd31333ad34fa549f47ea55e",
    "linux_arm64": "09a51632e4457f830d69ecef4af6fb22596d26815468d0efd218dc4de571ad69",
    "darwin_amd64": "d249d2fce9f0b0a6e4e6d29ea884f0eca00883a293746afd11f9be561902d265",
    "darwin_arm64": "caf8e49efa95dd3aeed8b4d3fb87153e315a293fdfaa072b0f632a8040b4660f",
}

SETTINGS = """rtspAddress: 127.0.0.1:{port}
rtspTransports: [tcp]
api: no
metrics: no
pprof: no
playback: no
rtmp: no
hls: no
webrtc: no
srt: no
pathDefaults:
  overridePublisher: no
paths:
  door:
  queue:
"""


def mediamtx(directory):
    machine = {"x86_64": "amd64", "aarch64": "arm64"}.get(
        platform.machine(), platform.machine()
    )
    target = f"{platform.system().lower()}_{machine}"
    if target not in DIGESTS:
        raise RuntimeError("Simulator supports Linux and macOS on x86-64 or ARM64")
    name = f"mediamtx_{VERSION}_{target}.tar.gz"
    archive = Path("tools") / name
    if not archive.exists():
        print(f"Fetching MediaMTX {VERSION} (~25 MB, MIT)", flush=True)
        archive.parent.mkdir(exist_ok=True)
        with urlopen(
            f"https://github.com/bluenviron/mediamtx/releases/download/{VERSION}/{name}",
            timeout=40,
        ) as response:
            data = response.read(32 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != DIGESTS[target]:
            raise RuntimeError("Unverified MediaMTX archive")
        archive.write_bytes(data)
    with archive.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != DIGESTS[target]:
            raise RuntimeError(
                "Invalid MediaMTX checksum. Remove the cached archive in tools/"
            )
        src.seek(0)
        with tarfile.open(fileobj=src, mode="r:gz") as tar:
            for leaf in ["mediamtx", "LICENSE"]:
                (directory / leaf).write_bytes(tar.extractfile(leaf).read())
    binary = directory / "mediamtx"
    binary.chmod(0o700)
    return binary


def prepare(source, target, seconds, fps=STREAM_FPS):
    """Play each recording once in capture order, with headroom for RTSP setup."""
    duration = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=duration",
                "-select_streams",
                "v:0",
                "-of",
                "default=nk=1:nw=1",
                source,
            ]
        )
    )
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Demo recording must have a positive duration")
    stretch = max(1, (seconds + 4) / duration)
    graph = f"settb=AVTB,setpts={stretch:.8f}*(PTS-STARTPTS),fps={fps}"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-threads",
            "1",
            "-i",
            source,
            "-filter_threads",
            "1",
            "-vf",
            graph,
            "-map",
            "0:v:0",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-preset",
            "ultrafast",
            "-crf",
            "19",
            "-g",
            str(KEYFRAME_INTERVAL),
            "-keyint_min",
            str(KEYFRAME_INTERVAL),
            "-sc_threshold",
            "0",
            "-bf",
            "0",
            "-an",
            "-map_metadata",
            "-1",
            "-t",
            str(seconds + 3),
            target,
        ],
        check=True,
    )
    return round(stretch, 4)


def terminate(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


class Simulator:
    """Consumes a caller-owned ExitStack so failed setup cannot strand a publisher."""

    def __init__(
        self, stack, names, duration, source_dir=Path("web/sample"), fps=STREAM_FPS
    ):
        self.stack = stack
        self.fps = fps
        self.folder = Path(
            stack.enter_context(TemporaryDirectory(dir="outputs"))
        ).resolve()
        binary = mediamtx(self.folder)
        self.stretch = {}
        self.hashes = {}
        self.files = {}
        for name in names:
            source = source_dir / f"{name}.mp4"
            with source.open("rb") as handle:
                self.hashes[name] = hashlib.file_digest(handle, "sha256").hexdigest()
            self.files[name] = self.folder / source.name
            self.stretch[name] = prepare(source, self.files[name], duration, fps)

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        config = self.folder / "mediamtx.yml"
        config.write_text(SETTINGS.format(port=port))
        self.urls = {name: f"rtsp://127.0.0.1:{port}/{name}" for name in names}
        self.ready = threading.Event()
        self.restored = {name: threading.Event() for name in names}
        self.children = {}
        self.published = {}
        # Prevent ambient MTX_* configuration overrides, including exposed ports.
        broker = subprocess.Popen(
            [binary, config],
            env={"PATH": os.environ["PATH"]},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        stack.callback(terminate, broker)
        threading.Thread(target=self._observe, args=(broker,), daemon=True).start()
        if not self.ready.wait(5) or broker.poll() is not None:
            raise RuntimeError("Loopback RTSP server did not start")

    def _observe(self, broker):
        with broker.stdout as lines:
            for line in lines:
                if "listener opened on 127.0.0.1" in line:
                    self.ready.set()
                for name in self.urls:
                    if f"is publishing to path '{name}'" in line:
                        self.published[name] = time.monotonic()
                        self.restored[name].set()

    def publish(self, name, offset=0.0):
        self.restored[name].clear()
        # Round forward to a known keyframe. Never republish a pre-fault frame.
        keyframe = math.ceil(offset * self.fps / KEYFRAME_INTERVAL)
        start = keyframe * KEYFRAME_INTERVAL / self.fps
        self.children[name] = child = subprocess.Popen(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-re",
                "-ss",
                str(start),
                "-i",
                self.files[name],
                "-c:v",
                "copy",
                "-an",
                "-rtsp_transport",
                "tcp",
                "-f",
                "rtsp",
                self.urls[name],
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.stack.callback(terminate, child)

    def start(self):
        for name in self.urls:
            self.publish(name)
        for name in self.urls:
            if not self.restored[name].wait(5):
                raise RuntimeError(f"RTSP publication failed for {name}")

    def interrupt(self, stop_at, downtime, stalled, cancelled, notify):
        """Run in a separate thread so process control never holds up another reader."""
        if cancelled.wait(max(0, stop_at - time.monotonic())):
            return
        child = self.children["door"]
        cut = time.monotonic()
        if stalled:
            child.send_signal(signal.SIGSTOP)
        else:
            child.kill()
            child.wait()
        notify(
            cut, "stopped", "Publisher suspended" if stalled else "Publisher stopped"
        )
        if cancelled.wait(downtime):
            return
        if stalled:
            # Discard the stalled socket and backlog rather than releasing stale frames.
            child.kill()
            child.wait()
        self.publish("door", time.monotonic() - self.published["door"])
        if self.restored["door"].wait(5):
            notify(
                self.published["door"],
                "restored",
                "RTSP server accepted the new publisher",
            )
