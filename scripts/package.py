"""Build release downloads from an explicit sample-only list. No user recordings."""

from pathlib import Path
import hashlib
import re
import posixpath
import zipfile

RELEASE = Path("release")
REPLAY = "StoreFlow-replay.zip"
FILES = [
    "index.html",
    "CREDITS.txt",
    "app.js",
    "draw.js",
    "editor.js",
    "monitor.js",
    "ui.js",
    "styles.css",
    "mark.svg",
    "fonts/Manrope.ttf",
    "fonts/OFL.txt",
    "fonts/SOURCE.md",
    "sample/live.json",
    "sample/live-door.jpg",
    "sample/live-queue.jpg",
    "sample/baseline.json",
    "sample/comparison.json",
    *(
        f"sample/{name}{suffix}"
        for name in ("door", "queue")
        for suffix in (
            ".mp4",
            ".json",
            "-events.csv",
            "-counts.csv",
            "-summary.json",
            "-report.html",
        )
    ),
]
ASSETS = [
    "StoreFlow.mp4",
    "Comparison.mp4",
    "Pilot.mp4",
    "Entrance.mp4",
    "Diagnostic.jpg",
    "door-report.pdf",
    "queue-report.pdf",
    REPLAY,
    "Measurements.zip",
]


def documentation(bundle, name):
    # Resolve source-tree links in the smaller standalone archives.
    root = "https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/blob/v1.0.0/"

    def link(match):
        path = match.group(1)
        if path.startswith(("https://", "http://", "#")):
            return match.group(0)
        url = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        return f"]({root}{url})"

    text = re.sub(r"\]\(([^)]+)\)", link, Path(name).read_text())
    bundle.writestr(name, text)


def package():
    RELEASE.mkdir(exist_ok=True)
    with zipfile.ZipFile(RELEASE / REPLAY, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(Path("web") / f)
        z.write("scripts/serve.py")
        documentation(z, "NOTICES.md")
        z.writestr(
            "Makefile",
            "demo:\n\tpython3 scripts/serve.py demo\nstop:\n\tpython3 scripts/serve.py stop\n",
        )
        z.writestr(
            "START.txt",
            "StoreFlow | Masked camera recordings and recorded analytics\n\nExtract everything. From this folder, run make demo or python3 scripts/serve.py demo.\nVisit http://127.0.0.1:9000/ in a browser that can play H.264. Stop with Ctrl+C.\nChoose Market passage, then Track review. Open Stream health for a recorded RTSP failure.\nNo model, camera or account needed. This bundle has no upload service.\n\nFull docs and licensing context at https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics\n",
        )
    with zipfile.ZipFile(RELEASE / "Measurements.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for file in [
            "README.md",
            "scores.json",
            "matches.svg",
            "diff.json",
            "live.md",
            "live.svg",
            "live.json",
            "live-single.json",
            "live-4fps.json",
            "live-stuck.json",
        ]:
            if file.endswith(".md"):
                documentation(z, "results/" + file)
            else:
                z.write("results/" + file)
        for name in ["door", "queue", "normal", "dim", "stress", "later"]:
            for v in ["baseline", "adjusted"]:
                z.write(f"results/{name}-{v}.json")
            z.write(f"fixtures/{name}.json")
        for name in ["door", "queue"]:
            for ext in ["counts.csv", "events.csv", "summary.json"]:
                z.write(f"web/sample/{name}-{ext}")
        for f in [
            "docs/evaluation.md",
            "docs/live.md",
            "docs/footage.md",
            "docs/diagnosis.md",
            "docs/images/comparison.png",
            "fixtures/audit.json",
            "web/sample/live.json",
            "web/CREDITS.txt",
            "NOTICES.md",
        ]:
            if f.endswith(".md"):
                documentation(z, f)
            else:
                z.write(f)
    sums = [
        f"{hashlib.sha256((RELEASE / f).read_bytes()).hexdigest()}  {f}" for f in ASSETS
    ]
    (RELEASE / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")


if __name__ == "__main__":
    package()
