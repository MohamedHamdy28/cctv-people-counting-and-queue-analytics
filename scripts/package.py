"""Build release downloads from an explicit sample-only list. No user recordings."""

from pathlib import Path
import argparse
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
        for name in ("door", "queue", "entrance", "checkout", "carts")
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
    "Supermarket.mp4",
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
    root = "https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/blob/v1.3.0/"

    def link(match):
        path = match.group(1)
        if path.startswith(("https://", "http://", "#")):
            return match.group(0)
        url = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        return f"]({root}{url})"

    text = re.sub(r"\]\(([^)]+)\)", link, Path(name).read_text())
    bundle.writestr(name, text)


def package(boxes=False):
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
            "StoreFlow | Masked camera recordings and recorded analytics\n\nExtract everything. From this folder, run make demo or python3 scripts/serve.py demo.\nVisit http://127.0.0.1:9000/ in a browser that can play H.264. Stop with Ctrl+C.\nChoose Supermarket gate, Store entrance and Checkout line to inspect real supermarket views. Track review shows the original market test. Open Stream health for a recorded RTSP failure.\nNo model, camera or account needed. This bundle has no upload service.\n\nFull docs and licensing context at https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics\n",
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
        STORES = ("entrance", "entrance2", "exit", "checkout", "lane")
        HOLDOUT = ("lobby", "register")
        DEV, TEMPORAL, TEST = ("door", "queue"), ("later",), ("normal", "dim", "stress")
        PROFILES = ("legacy", "tracker", "detail", "crowd", "steady")
        if boxes:
            if __package__:
                from .verify_boxes import check, MODELS
            else:
                from verify_boxes import check, MODELS
            for camera in (*DEV, *TEMPORAL, *TEST, *STORES, *HOLDOUT):
                for model in MODELS:
                    path = check(camera, model, Path("outputs"))
                    z.write(path, "detections/" + path.name)
            for camera in ("carts", "high", "forecourt"):
                path = check(camera, MODELS[1], Path("outputs"))
                z.write(path, "detections/" + path.name)
        for key in ("README.md", "timing.md"):
            documentation(z, "results/guard/" + key)
        for key in (
            "diff.json",
            "scores.json",
            "local.json",
            "timing.json",
            "crossings.svg",
            "live-failure.json",
            "live-single.json",
            "live-stuck.json",
        ):
            z.write("results/guard/" + key)
        for camera in (*DEV, *TEMPORAL, *TEST, *STORES, *HOLDOUT, "carts", "high"):
            for profile in ("crowd", "guard"):
                z.write(f"results/guard/{camera}-{profile}.json")
        for camera in (
            "carts",
            "high",
            "forecourt",
            "pavement",
            "high-left",
            "high-right",
        ):
            z.write(f"fixtures/{camera}.json")
            z.write(f"configs/{camera}.json")
        documentation(z, "results/lane/README.md")
        documentation(z, "docs/lane.md")
        for item in (
            "public",
            "local",
            "forecourt-guard",
            "forecourt-lane",
            "pavement-guard",
            "high-left-guard",
            "high-left-lane",
            "high-right-guard",
            "high-right-lane",
            "live-failure",
            "live-single",
            "live-stuck",
            "live-isolated",
        ):
            z.write(f"results/lane/{item}.json")
        documentation(z, "results/crowd/README.md")
        for key in (
            "profiles.json",
            "scores.json",
            "crowd.svg",
            "live-single.json",
            "live-stuck.json",
            "live-failure.json",
            "live-isolated.json",
        ):
            z.write("results/crowd/" + key)
        for camera in (*DEV, *TEMPORAL, *TEST, *STORES, *HOLDOUT):
            for profile in PROFILES:
                z.write(f"results/crowd/{camera}-{profile}.json")
        for camera in (*STORES, *HOLDOUT):
            z.write(f"fixtures/{camera}.json")
            z.write(f"configs/{camera}.json")
        for name in ["door", "queue", "entrance", "checkout", "carts"]:
            for ext in ["counts.csv", "events.csv", "summary.json"]:
                z.write(f"web/sample/{name}-{ext}")
        for f in [
            "docs/guard.md",
            "docs/cctv.md",
            "docs/recordings.md",
            "docs/evaluation.md",
            "docs/crowd.md",
            "docs/supermarkets.md",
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
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--boxes",
        action="store_true",
        help="Include verified public fixture detections after make evaluate-crowd",
    )
    package(parser.parse_args().boxes)
