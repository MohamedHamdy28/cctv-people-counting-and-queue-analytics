"""Compose evidence videos from the bundled pixel replays and local RTSP trace.

No prediction runs here. The renderer reads immutable exported per-frame results.
"""

from functools import lru_cache
from pathlib import Path
from bisect import bisect_right
import os
import subprocess
import shutil
import json

from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np

ROOT = Path("web/sample")
DEST = Path("release")
PRIVATE = Path(os.getenv("STOREFLOW_HANDOFF", "../StoreFlow-media"))
NAVY = "#081F27"
MINT = "#7BEBC6"
WHITE = "#F8FFFF"
PALE = "#BDD2D2"
BLUE = "#8DCEFF"
GOLD = "#FFCA79"
RED = "#FF9893"
PANEL = "#103039"
LINE = "#28505A"
S = (1280, 720)


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text())


@lru_cache(None)
def font(size, bold):
    f = ImageFont.truetype("web/fonts/Manrope.ttf", size)
    f.set_variation_by_axes([800 if bold else 550])
    return f


def txt(draw, x, y, s, size=24, color=WHITE, bold=True, anchor="lm", maxw=None):
    f = font(size, bold)
    while maxw and f.getlength(s) > maxw:
        size -= 1
        f = font(size, bold)
    draw.text((x, y), s, font=f, anchor=anchor, fill=color)


def panel(d, x, y, w, h, r=14, fill=PANEL):
    d.rounded_rectangle(
        (x, y, x + w, y + h), radius=r, fill=fill, outline=LINE, width=1
    )


def paste(im, pic, x, y, w, h, rad=14):
    mask = Image.new("L", (w, h))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=rad, fill=255)
    im.paste(pic.resize((w, h), Image.Resampling.BILINEAR), (x, y), mask)


def frame(chapter, headline):
    im = Image.new("RGB", S, NAVY)
    d = ImageDraw.Draw(im)
    d.polygon(
        [
            (48, 35),
            (57, 24),
            (83, 24),
            (76, 32),
            (61, 32),
            (55, 39),
            (60, 45),
            (52, 45),
            (48, 40),
        ],
        fill=MINT,
    )
    d.polygon(
        [
            (82, 47),
            (73, 58),
            (47, 58),
            (54, 50),
            (69, 50),
            (74, 44),
            (69, 38),
            (78, 38),
            (82, 43),
        ],
        fill=MINT,
    )
    d.polygon([(60, 40), (63, 36), (69, 42), (66, 46)], fill=WHITE)
    txt(d, 97, 40, "StoreFlow", 27)
    txt(d, 260, 41, chapter.upper(), 18, MINT)
    txt(d, 1232, 41, "SYNTHETIC FOOTAGE", 17, PALE, True, "rm")
    d.line((48, 75, 1232, 75), LINE, 2)
    txt(d, 48, 118, headline, 41, maxw=1184)
    return im, d


def caption(d, a, b):
    d.rounded_rectangle((48, 598, 55, 681), radius=3, fill=MINT)
    txt(d, 76, 619, a, 28, WHITE, maxw=1150)
    txt(d, 76, 661, b, 23, PALE, False, maxw=1150)


def chart(d, x, y, w, h, series, t, key, color):
    maxval = max(1, max(r[key] for r in series))
    duration = series[-1]["t"]
    points = [
        (x + int(w * r["t"] / duration), y + h - int(h * r[key] / maxval))
        for r in series
    ]
    for u in [0, 0.5, 1]:
        d.line((x, y + h * u, x + w, y + h * u), LINE, 1)
    d.line(points, LINE, 3)
    k = min(len(series) - 1, round(t * 10))
    if k:
        d.line(points[: k + 1], color, 4)
    px, py = points[k]
    d.ellipse((px - 6, py - 6, px + 6, py + 6), fill=WHITE)
    txt(d, x, y + h + 23, "0 s", 16, PALE)
    txt(d, x + w, y + h + 23, "20 s", 16, PALE, True, "rm")


class Story:
    def __init__(self):
        self.runs = {k: read(k) for k in ("door", "queue", "baseline")}
        self.live = read("live")
        self.sprites = {
            k: Image.open("web/" + c["sprite"]).convert("RGB")
            for k, c in self.live["cameras"].items()
        }
        self.clips = {}
        for k in ("door", "queue"):
            c = cv2.VideoCapture(str(ROOT / (k + ".mp4")))
            self.clips[k] = []
            while True:
                ok, im = c.read()
                if not ok:
                    break
                self.clips[k].append(
                    Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
                )
            c.release()
            assert len(self.clips[k]) == len(self.runs[k]["frames"])

    def view(self, key, t, diagnostic=False):
        i = min(199, round(10 * t))
        im = self.clips["door" if key == "baseline" else key][i].copy()
        data = self.runs[key]
        c = data["config"]
        f = data["frames"][i]
        d = ImageDraw.Draw(im, "RGBA")

        def xy(pt):
            return tuple(round(z * n) for z, n in zip(pt, (960, 540)))

        if key == "queue":
            pts = [xy(p) for p in c["zone"]]
            d.polygon(pts, fill=(123, 235, 198, 50), outline=MINT, width=5)
        else:
            a, b = map(xy, c["line"])
            d.line([a, b], NAVY, 9)
            d.line([a, b], MINT, 5)
            d.line([(480, 400), (555, 400)], MINT, 6)
            d.polygon([(555, 388), (555, 412), (573, 400)], MINT)
            d.rounded_rectangle((580, 378, 628, 421), 6, fill=NAVY)
            txt(d, 604, 399, "IN", 23, MINT, True, "mm")
        for tr in f["tracks"]:
            x, y = xy(tr["box"][:2])
            r, b = xy(tr["box"][2:])
            color = (MINT if tr["id"] % 2 == 0 else BLUE) if diagnostic else MINT
            if diagnostic or key == "door" or tr["queued"]:
                d.rectangle((x - 2, y - 2, r + 2, b + 2), outline=NAVY, width=8)
                d.rectangle((x, y, r, b), outline=color, width=4)
                p = (x + r) // 2
                d.ellipse(
                    (p - 7, b - 7, p + 7, b + 7), fill=color, outline=NAVY, width=2
                )
                if diagnostic:
                    trail = []
                    for row in data["frames"][max(0, i - 17) : i + 1]:
                        for old in row["tracks"]:
                            if old["id"] == tr["id"]:
                                q = old["box"]
                                trail.append(xy([(q[0] + q[2]) / 2, q[3]]))
                    if len(trail) > 1:
                        d.line(trail, color, width=6)
                    d.rounded_rectangle((p - 31, y - 52, p + 31, y), 8, fill=NAVY)
                    txt(d, p, y - 27, "#" + str(tr["id"]), 31, color, True, "mm")
        if diagnostic:
            im = im.crop((144, 45, 816, 423))
        return im, f

    def dual(self, time):
        im, d = frame(
            "01    /    Store overview", "How many came in? When did the queue grow?"
        )
        for j, key in enumerate(("door", "queue")):
            x = 48 + 600 * j
            pic, f = self.view(key, time)
            paste(im, pic, x, 170, 584, 329)
            txt(d, x, 546, "Main entrance" if not j else "Checkout", 25)
            value = (
                f"{f['entries']} in   /   {f['exits']} out"
                if not j
                else f"{f['queue']} in zone"
            )
            txt(d, x + 556, 546, value, 30, MINT, True, "rm")
        a = self.runs["door"]["summary"]
        b = self.runs["queue"]["summary"]
        caption(
            d,
            f"Two 20-second examples    /    {a['entries']} entries, {a['exits']} exits    /    {b['peak']} at checkout peak",
            "Review each passage and see exactly when a queue alert fired.",
        )
        return im

    def single(self, key, t):
        queue = key == "queue"
        pic, f = self.view(key, t)
        im, d = frame(
            "03    /    Checkout" if queue else "02    /    Main entrance",
            "When should another till open?"
            if queue
            else "Count passages in both directions",
        )
        paste(im, pic, 48, 160, 736, 414)
        panel(d, 805, 160, 427, 414)
        txt(
            d,
            835,
            200,
            ("CHECKOUT" if queue else "DOORWAY") + f"     /     {f['t']:04.1f} s",
            20,
            PALE,
        )
        for j, (label, k) in enumerate(
            [("In zone", "queue"), ("Peak", "peak")]
            if queue
            else [("Entries", "entries"), ("Exits", "exits")]
        ):
            x = 835 + j * 185
            txt(d, x, 260, label, 24)
            txt(d, x, 327, str(f[k]), 69, MINT if not j else WHITE)
        txt(
            d,
            835,
            399,
            "People inside the zone" if queue else "Entries so far",
            21,
            PALE,
        )
        chart(
            d,
            835,
            438,
            360,
            69,
            self.runs[key]["frames"],
            t,
            "queue" if queue else "entries",
            MINT,
        )
        if queue:
            if t < 8.3:
                caption(
                    d,
                    "The rule requires three people for two seconds.",
                    "The polygon measures presence. Individual wait times are unknown.",
                )
            elif t < 10.3:
                caption(
                    d,
                    "One alert fired at 8.3 s.",
                    "The count stayed above the threshold as another shopper approached.",
                )
            elif t < 15.6:
                caption(
                    d,
                    "Peak of five people at 10.3 s.",
                    "The alert stays open while the queue is busy. No repeat notifications.",
                )
            else:
                caption(
                    d,
                    "The alert cleared at 15.6 s.",
                    "The count fell below three. A new sustained queue can trigger another alert.",
                )
        else:
            if t < 4.9:
                caption(
                    d,
                    "Follow the anchor at each person’s feet.",
                    "An entry requires movement across the line in the direction of the arrow.",
                )
            elif t < 6.8:
                caption(
                    d,
                    "The shopper in orange pauses at the door.",
                    "A pause alone does not count. Watch as the two people overlap.",
                )
            elif t < 9:
                caption(
                    d,
                    "One person entered and one left at 6.8 s.",
                    "Net flow stayed the same. The event log recorded both movements.",
                )
            elif t >= 14:
                caption(
                    d,
                    "Four entries and two exits by the end of the clip.",
                    "These are passages. A returning visitor can cross the line again.",
                )
            else:
                caption(
                    d,
                    "One more entry. The shopper behind turns back.",
                    "A U-turn on the near side adds nothing to the count.",
                )
        return im

    def compare(self, t):
        im, d = frame(
            "04    /    Tracking diagnosis     ·     slow motion",
            "One overlap hid two crossings",
        )
        for j, key in enumerate(("baseline", "door")):
            x = 48 + j * 600
            pic, f = self.view(key, t, True)
            paste(im, pic, x, 169, 584, 329)
            run = self.runs[key]
            count = sum(
                1
                for e in run["events"]
                if e["kind"] in ("entry", "exit")
                and abs(e["t"] - 6.8) <= 1
                and e["t"] <= f["t"]
            )
            txt(
                d,
                x,
                543,
                ("Baseline" if not j else "Adjusted")
                + f"   /   IoU {run['config']['iou']:.2f}",
                24,
            )
            txt(
                d,
                x + 556,
                543,
                f"{count} of 2",
                29,
                GOLD if not j else MINT,
                True,
                "rm",
            )
        if t < 6.5:
            caption(
                d,
                "Follow track 2 in orange and track 3 in blue.",
                "Both replays use the same YOLOX-Tiny detections and the same frames.",
            )
        elif t < 7.2:
            caption(
                d,
                "At 6.7 s only one detection survives the overlap.",
                "The baseline swaps the track numbers as the shoppers move apart.",
            )
        else:
            caption(
                d,
                "Lowering the overlap threshold recovered both passages.",
                "Full doorway clip    /    4 of 6 matched before, 6 of 6 after. Crowds remain difficult.",
            )
        return im

    def drill(self, t):
        im, d = frame(
            "05    /    Local RTSP test     ·     2× speed",
            "Did checkout keep counting during the outage?",
        )
        for j, k in enumerate(("door", "queue")):
            cam = self.live["cameras"][k]
            rows = cam["frames"]
            f = rows[bisect_right([r["t"] for r in rows], t) - 1]
            x = 48 + 600 * j
            valid = [s for s in cam["sprites"] if s["t"] <= t]
            if f["state"] == "online" and valid and t - valid[-1]["t"] < 1.4:
                cell = valid[-1]["cell"]
                u, v = cell % 5 * 480, cell // 5 * 270
                paste(
                    im, self.sprites[k].crop((u, v, u + 480, v + 270)), x, 169, 584, 329
                )
                d.rounded_rectangle((x + 14, 181, x + 194, 221), 9, fill=NAVY)
                txt(d, x + 27, 201, f"Frame   {valid[-1]['t']:.2f} s", 19, MINT)
            else:
                panel(d, x, 169, 584, 329)
                txt(d, x + 292, 290, "No frame", 43, RED, True, "mm")
                txt(d, x + 292, 363, "Occupancy unknown", 24, PALE, False, "mm")
            label = "Checkout" if j else "Entrance"
            value = f"{f['queue']} in zone" if j else f["state"].title()
            txt(d, x, 543, label, 24)
            txt(
                d,
                x + 556,
                543,
                value,
                29,
                MINT if f["state"] == "online" else RED,
                True,
                "rm",
            )
        s = self.live["summary"]
        if t < 27:
            caption(
                d,
                "Two independent feeds on one CPU.",
                "Local RTSP drill at 2× speed. Evidence frames sampled about once a second.",
            )
        elif t < 38.44:
            caption(
                d,
                f"Doorway signal lost. Checkout processed {s['other_frames']} frames while it was down.",
                f"Publisher down {s['source_down_s']:.2f} s    /    Observed gap {s['offline_s']:.2f} s    /    Crossings in the gap are unknown.",
            )
        else:
            caption(
                d,
                f"The first frame arrived {s['reconnect_s']:.2f} s after the publisher returned.",
                "Confirmed totals survived. Tracking restarted and occupancy stayed unknown.",
            )
        return im

    def end(self):
        im, d = frame("06    /    Evidence export", "From a count to the exact frame")
        panel(d, 48, 168, 670, 401)
        txt(d, 80, 215, "Entrance events", 28)
        txt(d, 685, 215, "CSV", 20, MINT, True, "rm")
        for i, e in enumerate(self.runs["door"]["events"]):
            y = 264 + 46 * i
            d.line((80, y - 19, 684, y - 19), LINE, 1)
            txt(d, 80, y + 2, f"{e['t']:05.2f} s", 20, PALE)
            txt(
                d,
                252,
                y + 2,
                e["kind"].title(),
                22,
                MINT if e["kind"] == "entry" else BLUE,
            )
            txt(d, 680, y + 2, f"Track {e['track']:02d}", 20, WHITE, True, "rm")
        panel(d, 740, 168, 492, 401)
        txt(d, 773, 213, "Operator report", 28)
        txt(d, 1195, 213, "PDF", 20, MINT, True, "rm")
        paste(im, self.view("queue", 11)[0], 773, 252, 426, 239, 11)
        txt(d, 773, 531, "5 at peak    /    1 alert", 24)
        score = json.loads(Path("results/scores.json").read_text())["held-out"][
            "adjusted"
        ]
        caption(
            d,
            f"Held-out test    /    {score['tp']} of {score['ref_entries'] + score['ref_exits']} crossings matched on three synthetic clips.",
            "Check your own camera angle, lighting and busy periods before relying on counts.",
        )
        return im


def encode(path, images, fps=10):
    w, h = S
    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-framerate",
        str(fps),
        "-i",
        "-",
        "-map_metadata",
        "-1",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-r",
        "20",
        "-g",
        "40",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
        for im in images:
            p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("Video encoding failed")


def overview(story):
    for i in range(590):
        t = i / 10
        if i < 70:
            yield story.dual(5.3 + t)
        elif i < 190:
            yield story.single("door", 1.8 + t - 7)
        elif i < 300:
            yield story.single("queue", 5.3 + t - 19)
        elif i < 430:
            yield story.compare(4.25 + (t - 30) * 0.39)
        elif i < 530:
            yield story.drill(24.5 + 2 * (t - 43))
        else:
            if i == 530:
                end = story.end()
            yield end


def pdf():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium") or shutil.which("google-chrome")
        )
        page = browser.new_page()
        for name in ["door", "queue"]:
            page.set_content((ROOT / f"{name}-report.html").read_text())
            page.pdf(
                path=str(DEST / f"{name}-report.pdf"),
                prefer_css_page_size=True,
                print_background=True,
                display_header_footer=False,
            )
        browser.close()


def main():
    DEST.mkdir(exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    s = Story()
    if os.getenv("POSTERS_ONLY"):
        for i, im in enumerate(overview(s)):
            if i in [15, 93, 139, 263, 390, 474, 516, 567]:
                im.save(DEST / f"check{i}.png")
        return

    encode(DEST / "Comparison.mp4", (s.compare(3.6 + 0.04 * i) for i in range(160)))
    encode(
        DEST / "Pilot.mp4",
        (s.single(key, i / 10) for key in ("door", "queue") for i in range(200)),
    )
    s.compare(7.8).save(DEST / "Diagnostic.jpg", quality=96)
    from storeflow.pipeline import annotate
    from storeflow.engine import Config

    run = s.runs["door"]
    cfg = Config(**run["config"])

    def annotated():
        for image, row in zip(s.clips["door"], run["frames"]):
            bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
            yield Image.fromarray(
                cv2.cvtColor(annotate(bgr, row, cfg), cv2.COLOR_BGR2RGB)
            ).resize(S)

    encode(DEST / "Entrance.mp4", annotated())
    pdf()
    encode(DEST / "StoreFlow.mp4", overview(s))
    for filename in ("StoreFlow.mp4", "Comparison.mp4", "Pilot.mp4", "Diagnostic.jpg"):
        shutil.copyfile(DEST / filename, PRIVATE / filename)
    shutil.copyfile(DEST / "door-report.pdf", PRIVATE / "Report.pdf")


if __name__ == "__main__":
    main()
