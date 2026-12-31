"""Compose evidence videos from the bundled pixel replays and local RTSP trace.

No prediction runs here. The renderer reads immutable exported per-frame results.
"""

from functools import lru_cache
from pathlib import Path
from bisect import bisect_right
import os
from math import hypot
import subprocess
import shutil
import json

from PIL import Image, ImageDraw, ImageFont
import cv2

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


MARKET = "Elekes Andor · Art Market Budapest 2024 (5)"
WAITING = "Kónya, Boomers & Sieben · Bochum waiting study · 10.34735/ped.2020.2"
BOTH = "Elekes Andor · Art Market Budapest 2024 (5)    /    Kónya, Boomers & Sieben · Bochum waiting study"


def credit(draw, source):
    txt(draw, 48, 694, source, 16, PALE, False, maxw=818)
    txt(draw, 1232, 694, "CC BY 4.0    /    Masked and adapted", 16, PALE, True, "rm")


def frame(chapter, headline, source=BOTH):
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
    txt(d, 1232, 41, "MASKED RECORDINGS", 17, PALE, True, "rm")
    credit(d, source)
    d.line((48, 75, 1232, 75), LINE, 2)
    txt(d, 48, 118, headline, 41, maxw=1184)
    return im, d


def caption(d, a, b):
    d.rounded_rectangle((48, 596, 55, 666), radius=3, fill=MINT)
    txt(d, 76, 608, a, 28, WHITE, maxw=1150)
    txt(d, 76, 650, b, 23, PALE, False, maxw=1150)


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


def chart(d, x, y, w, h, run, i, key, color):
    series = run["frames"]
    maximum = max(1, max(r[key] for r in series))
    duration = run["duration"]
    points = []
    for j, row in enumerate(series):
        u = x + round(w * row["t"] / duration)
        v = y + h - round(h * row[key] / maximum)
        if points:
            points.append((u, points[-1][1]))
        points.append((u, v))
        if j == i:
            cut = len(points)
    for offset in [0, 0.5, 1]:
        d.line((x, y + h * offset, x + w, y + h * offset), LINE, 1)
    d.line(points, "#54777E", 3)
    if cut > 1:
        d.line(points[:cut], color, 4)
    px, py = points[cut - 1]
    d.ellipse((px - 6, py - 6, px + 6, py + 6), fill=WHITE)
    for n in (0, 0.5, 1):
        txt(
            d,
            x + w * n,
            y + h + 25,
            f"{duration * n:g} s",
            16,
            PALE,
            True,
            {0: "lm", 0.5: "mm", 1: "rm"}[n],
        )


class Clip:
    """A single cached frame per camera, shared between paired tracking views."""

    def __init__(self, name, data):
        if data["synthetic"] or data["fps"] != 10:
            raise ValueError(f"Expected a 10 FPS camera recording for {name}")
        self.cap = cv2.VideoCapture(
            str(ROOT / (name + ".mp4")), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]
        )
        if int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) != len(data["frames"]):
            raise ValueError(f"Clip and measurements do not align for {name}")
        self.index = -1
        self.image = None

    def get(self, i):
        if self.index != i:
            if self.index + 1 != i:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, frame = self.cap.read()
            if not ok:
                raise RuntimeError(f"Missing video frame at {i}")
            self.image = frame
            self.index = i
        return self.image


def direction(draw, line, diagnostic=False):
    a, b = line
    draw.line([a, b], NAVY, 9)
    draw.line([a, b], MINT, 5)
    # Follow the positive normal of the configured segment in display coordinates.
    nx, ny = a[1] - b[1], b[0] - a[0]
    norm = hypot(nx, ny)
    nx, ny = nx / norm, ny / norm

    ratio = 0.5 if diagnostic else 0.89

    def shift(k, h=0):
        return (
            round(ratio * a[0] + (1 - ratio) * b[0] + nx * k - ny * h),
            round(ratio * a[1] + (1 - ratio) * b[1] + ny * k + nx * h),
        )

    draw.line([shift(0), shift(66)], NAVY, 11)
    draw.line([shift(0), shift(66)], MINT, 6)
    draw.polygon([shift(57, 14), shift(57, -14), shift(80)], MINT, NAVY, width=2)
    x, y = shift(113)
    draw.rounded_rectangle((x - 25, y - 20, x + 25, y + 20), 6, fill=NAVY)
    txt(draw, x, y - 1, "IN", 22, MINT, True, "mm")


def crossings(data):
    return [e for e in data["events"] if e["kind"] in ("entry", "exit")]


def plural(n, unit):
    return f"{n} {unit}" + ("" if n == 1 else "s")


class Story:
    def __init__(self):
        cv2.setNumThreads(1)
        self.runs = {k: read(k) for k in ("door", "queue", "baseline")}
        self.case = read("comparison")
        self.center = self.case["t"]
        self.clips = {k: Clip(k, self.runs[k]) for k in ("door", "queue")}
        self.live = None
        # Highlight the interrupted and recovered associations in the same time window.
        self.fragment = next(
            e["track"]
            for e in self.runs["baseline"]["events"]
            if e["kind"] == "review" and self.center <= e["t"] <= self.center + 1
        )
        self.second = self.nearby("door")[-1]

    def load_drill(self):
        self.live = read("live")
        if self.live["synthetic"] or self.live["source"] != "loopback-recordings":
            raise ValueError(
                "Regenerate the interruption trace from the masked recordings"
            )
        self.transition = {e["kind"]: e["t"] for e in self.live["timeline"]}
        self.sprites = {
            k: Image.open("web/" + c["sprite"]).convert("RGB")
            for k, c in self.live["cameras"].items()
        }

    def close(self):
        for c in self.clips.values():
            c.cap.release()

    def index(self, key, t):
        return max(0, min(len(self.runs[key]["frames"]) - 1, int(t * 10 + 0.00001)))

    def view(self, key, t, diagnostic=False):
        data = self.runs[key]
        i = self.index(key, t)
        frame = self.clips["door" if key == "baseline" else key].get(i)
        im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        cfg = data["config"]
        row = data["frames"][i]
        d = ImageDraw.Draw(im, "RGBA")

        def xy(pt):
            return tuple(round(z * n) for z, n in zip(pt, im.size))

        def anchor(box):
            return xy(
                ((box[0] + box[2]) / 2, box[1] + cfg["anchor"] * (box[3] - box[1]))
            )

        a, b = map(xy, cfg["line"])
        if key == "queue":
            pts = [xy(p) for p in cfg["zone"]]
            d.polygon(pts, fill=(123, 235, 198, 44), outline=NAVY, width=8)
            d.polygon(pts, outline=MINT, width=4)
        else:
            direction(d, [a, b], diagnostic)
        occupied = []
        low, high = sorted([a[1], b[1]])
        mid = (a[0] + b[0]) // 2
        for tr in row["tracks"]:
            x, y = xy(tr["box"][:2])
            r, bottom = xy(tr["box"][2:])
            px, py = anchor(tr["box"])
            if key == "queue":
                if not tr["queued"]:
                    continue
            elif (
                py < low - 25
                or py > high + 20
                or abs(px - mid) > (196 if diagnostic else 305)
            ):
                continue  # Keep the focus on the measured passage.
            color = MINT
            if diagnostic:
                if key == "baseline" and tr["id"] == self.fragment:
                    color = GOLD
                if key == "door" and tr["id"] == self.second["track"]:
                    color = BLUE
            if diagnostic:
                if not low <= py <= low + 0.54 * (high - low):
                    continue  # Center the comparison on the disputed pair.
                trail = []
                for oldrow in data["frames"][max(0, i - 13) : i + 1]:
                    for tr0 in oldrow["tracks"]:
                        if tr0["id"] == tr["id"]:
                            trail.append(anchor(tr0["box"]))
                if len(trail) > 1:
                    d.line(trail, NAVY, 8)
                    d.line(trail, color, 4)
            if key == "queue":
                # Dense groups stay legible with short corner marks and foot anchors.
                span = min(14, (r - x) // 3)
                for cx, cy, dx, dy in [
                    (x, y, 1, 1),
                    (r, y, -1, 1),
                    (x, bottom, 1, -1),
                    (r, bottom, -1, -1),
                ]:
                    points = [(cx + dx * span, cy), (cx, cy), (cx, cy + dy * span)]
                    d.line(points, NAVY, 7)
                    d.line(points, color, 4)
            else:
                d.rectangle((x - 2, y - 2, r + 2, bottom + 2), outline=NAVY, width=7)
                d.rectangle((x, y, r, bottom), outline=color, width=3)
            d.ellipse(
                (px - 7, py - 7, px + 7, py + 7), fill=color, outline=NAVY, width=2
            )
            if diagnostic:
                w = 36
                ty = max(y - 22, 101)
                while ty > 143 and any(
                    abs(px - tx) < 2 * w and abs(ty - v) < 42 for tx, v in occupied
                ):
                    ty -= 43
                occupied.append((px, ty))
                d.rounded_rectangle((px - w, ty - 20, px + w, ty + 20), 7, fill=NAVY)
                txt(d, px, ty - 1, "#" + str(tr["id"]), 26, color, True, "mm")
        if diagnostic:
            left = max(0, min(im.width - 576, mid - 288))
            top = max(0, min(im.height - 324, high - 416))
            im = im.crop((left, top, left + 576, top + 324))
        return im, row

    def dual(self, time):
        im, d = frame(
            "01    /    Camera review",
            "How much foot traffic? When did the area fill up?",
        )
        for j, (key, start) in enumerate((("door", 1.8), ("queue", 19.4))):
            x = 48 + 600 * j
            pic, f = self.view(key, time + start)
            paste(im, pic, x, 170, 584, 329)
            self.stamp(d, x + 14, 182, f["t"])
            txt(d, x, 541, self.runs[key]["name"], 25)
            value = (
                f"{f['entries']} in   /   {f['exits']} out"
                if not j
                else f"{f['queue']} in zone"
            )
            txt(d, x + 584, 541, value, 30, MINT, True, "rm")
        a = self.runs["door"]["summary"]
        b = self.runs["queue"]["summary"]
        caption(
            d,
            f"Full clips    /    {plural(a['entries'] + a['exits'], 'passage')} recorded    ·    {b['peak']} people at the zone peak",
            "Two independent recordings. Check each passage and see when the waiting area triggered an alert.",
        )
        return im

    @staticmethod
    def stamp(d, x, y, t, prefix=""):
        text = f"{prefix}{t:04.1f} s"
        width = round(font(19, True).getlength(text)) + 26
        d.rounded_rectangle((x, y, x + width, y + 40), 9, fill=NAVY)
        txt(d, x + 13, y + 19, text, 19, MINT)

    def single(self, key, t, pilot=False):
        queue = key == "queue"
        run = self.runs[key]
        cfg = run["config"]
        s = run["summary"]
        pic, f = self.view(key, t)
        section = (
            ("Example 2" if queue else "Example 1")
            if pilot
            else ("03" if queue else "02")
        )
        im, d = frame(
            section + "    /    " + ("One camera" if pilot else run["name"]),
            "Watch the waiting area fill up"
            if queue
            else "Check each direction separately",
            WAITING if queue else MARKET,
        )
        paste(im, pic, 48, 160, 736, 414)
        panel(d, 805, 160, 427, 414)
        txt(d, 835, 200, run["name"].upper() + f"     /     {f['t']:04.1f} s", 20, PALE)
        labels = (
            [("In zone", "queue"), ("Peak", "peak")]
            if queue
            else [("Entries", "entries"), ("Exits", "exits")]
        )
        for j, (label, k) in enumerate(labels):
            x = 835 + j * 185
            txt(d, x, 257, label, 24)
            txt(d, x, 323, str(f[k]), 68, MINT if not j else WHITE)
        txt(d, 835, 396, "People in zone" if queue else "Entries so far", 21, PALE)
        if queue and f["alert"]:
            panel(d, 1063, 378, 134, 37, 8, NAVY)
            txt(d, 1130, 396, "Alert active", 17, GOLD, True, "mm")
        chart(
            d,
            835,
            435,
            360,
            70,
            run,
            self.index(key, t),
            "queue" if queue else "entries",
            MINT,
        )
        if queue:
            events = [
                e
                for e in run["events"]
                if e["kind"] in ("alert", "clear") and e["t"] <= f["t"]
            ]
            current = events[-1] if events else None
            if current and current["kind"] == "clear":
                caption(
                    d,
                    f"Alert cleared at {current['t']:.1f} s.",
                    "The measured count dropped below the threshold. A sustained rise can trigger another alert.",
                )
            elif current and f["t"] >= s["peak_t"] and f["t"] - current["t"] > 2.0:
                observed = s["comparison"]["ref_peak"]
                caption(
                    d,
                    f"Measured peak of {s['peak']} people at {s['peak_t']:.1f} s.",
                    f"The AI-assisted count reached {observed} at {s['comparison']['ref_peak_t']:g} s. Overlap can hide people.",
                )
            elif current:
                caption(
                    d,
                    f"The alert opened at {current['t']:.1f} s.",
                    f"The count stayed at {cfg['threshold']} or more for {cfg['hold']:g} seconds. An open alert suppresses repeats.",
                )
            elif f["t"] < 13:
                caption(
                    d,
                    "Review the marked area before people arrive.",
                    "This overhead recording comes from a pedestrian study in Bochum.",
                )
            else:
                caption(
                    d,
                    f"Alert rule    /    At least {cfg['threshold']} people for {cfg['hold']:g} seconds.",
                    "Only sustained presence inside the polygon counts toward the alert.",
                )
        else:
            if f["t"] < 4:
                caption(
                    d,
                    "The arrow defines the entry direction across this passage.",
                    "The marker at each person’s feet must change sides to confirm a crossing.",
                )
            elif f["t"] < 8:
                caption(
                    d,
                    "Moving against the arrow records an exit.",
                    "The system keeps separate totals for each direction. People can cross more than once.",
                )
            elif f["t"] < 15:
                caption(
                    d,
                    "Only the marked segment counts.",
                    "Follow the temporary tracks near the line. The event log links each passage to its frame.",
                )
            elif f["t"] < 20:
                caption(
                    d,
                    "Look for movement in both directions.",
                    "The arrow marks entry. A person walking the other way counts as an exit.",
                )
            elif f["t"] < 23:
                caption(
                    d,
                    "Watch the pair approaching from the right.",
                    "Each confirmed passage has its own timestamp and a temporary track number.",
                )
            elif f["t"] < 26:
                caption(
                    d,
                    "One more crossing in the other direction.",
                    "The two directions stay separate so that opposite movements do not cancel out.",
                )
            else:
                check = s["comparison"]
                caption(
                    d,
                    f"Full recording    /    {check['tp']} of {check['tp'] + check['missed']} reference crossings matched.",
                    "Each match needs the correct direction within one second of an AI-assisted label.",
                )
        return im

    def nearby(self, key):
        return [e for e in crossings(self.runs[key]) if abs(e["t"] - self.center) <= 1]

    def compare(self, t):
        ref = self.case["expected"]
        im, d = frame(
            "04    /    Tracking diagnosis    ·    0.2× speed",
            "Two people cross together. Can we count both?",
            MARKET,
        )
        for j, key in enumerate(("baseline", "door")):
            x = 48 + j * 600
            pic, f = self.view(key, t, True)
            paste(im, pic, x, 169, 584, 329)
            self.stamp(d, x + 14, 182, f["t"])
            run = self.runs[key]
            count = sum(e["t"] <= f["t"] for e in self.nearby(key))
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
                x + 584,
                543,
                f"{count} of {ref} counted",
                25,
                GOLD if count < ref else MINT,
                True,
                "rm",
            )
        old, new = [
            self.runs[key]["summary"]["comparison"] for key in ("baseline", "door")
        ]
        event = self.second
        if t < self.center - 0.5:
            caption(
                d,
                "Both replays use the same frames and YOLOX-Tiny detections.",
                "Only the minimum box overlap for linking tracks changes. The arrow shows the crossing direction.",
            )
        elif t < event["t"] - 0.00001:
            caption(
                d,
                f"Follow #{self.fragment} on the left and #{event['track']} on the right.",
                "The baseline loses the second track at the line. The lower threshold lets it resume across the line.",
            )
        else:
            caption(
                d,
                f"Track #{event['track']} confirms the second crossing at {event['t']:.1f} s.",
                f"Market clip    /    {old['tp']} of {old['tp'] + old['missed']} matched before, {new['tp']} of {new['tp'] + new['missed']} after. A looser match can link neighbors.",
            )
        return im

    def drill(self, t):
        im, d = frame(
            "05    /    Loopback RTSP test    ·    2× speed",
            "Did the second camera keep processing?",
        )
        for j, k in enumerate(("door", "queue")):
            cam = self.live["cameras"][k]
            rows = cam["frames"]
            f = rows[bisect_right([r["t"] for r in rows], t) - 1]
            x = 48 + 600 * j
            valid = [s for s in cam["sprites"] if s["t"] <= t and s["t"] >= t - 1.3]
            online = f["state"] == "online"
            if online and valid:
                cell = valid[-1]["cell"]
                u, v = cell % 5 * 480, cell // 5 * 270
                paste(
                    im, self.sprites[k].crop((u, v, u + 480, v + 270)), x, 169, 584, 329
                )
                self.stamp(d, x + 14, 182, valid[-1]["t"], "Frame   ")
            else:
                panel(d, x, 169, 584, 329)
                txt(
                    d,
                    x + 292,
                    290,
                    "No frame" if not online else "No saved image",
                    42,
                    RED if not online else PALE,
                    True,
                    "mm",
                )
                txt(
                    d,
                    x + 292,
                    361,
                    "Passages unknown" if not online else "Metrics only",
                    24,
                    PALE,
                    False,
                    "mm",
                )
            txt(d, x, 543, cam["name"], 24)
            value = f["state"].title()
            if online:
                value += f"   /   {f['processed']} frames"
            txt(d, x + 584, 543, value, 24, MINT if online else RED, True, "rm", 350)
        s = self.live["summary"]
        if t < self.transition["gap"]:
            caption(
                d,
                "Two camera recordings stream over local RTSP.",
                "This replay runs at twice the test speed. Evidence images were sampled once a second.",
            )
        elif t < self.transition["recovery"]:
            caption(
                d,
                f"Market feed lost. The other feed processed {s['other_frames']} frames while the publisher was down.",
                f"Publisher down {s['source_down_s']:.2f} s    /    Observed gap {s['offline_s']:.2f} s    /    Missing passages stay unknown.",
            )
        else:
            caption(
                d,
                f"The first usable frame arrived {s['reconnect_s']:.2f} s after the publisher returned.",
                "Confirmed counts carry forward. Tracks restart so that movement across the gap cannot add a crossing.",
            )
        return im

    def end(self):
        im, d = frame(
            "06    /    Evidence export",
            "Check the event log against the recording",
            WAITING,
        )
        panel(d, 48, 168, 670, 401)
        txt(d, 80, 215, "Market passage    /    First six events", 26, maxw=490)
        txt(d, 685, 215, "CSV", 20, MINT, True, "rm")
        for i, e in enumerate(self.runs["door"]["events"][:6]):
            y = 268 + 46 * i
            d.line((80, y - 19, 684, y - 19), LINE, 1)
            txt(d, 80, y + 2, f"{e['t']:05.2f} s", 20, PALE)
            txt(
                d,
                252,
                y + 2,
                e["kind"].title(),
                22,
                {"entry": MINT, "exit": BLUE}.get(e["kind"], GOLD),
            )
            label = f"Track {e['track']:02d}" if e["track"] is not None else "Zone"
            txt(d, 680, y + 2, label, 20, WHITE, True, "rm")
        panel(d, 740, 168, 492, 401)
        txt(d, 773, 213, "Waiting area report", 27)
        txt(d, 1195, 213, "PDF", 20, MINT, True, "rm")
        q = self.runs["queue"]["summary"]
        paste(im, self.view("queue", q["peak_t"])[0], 773, 252, 426, 239, 11)
        txt(
            d,
            773,
            531,
            f"{q['peak']} at peak    /    {plural(len(q['alerts']), 'alert')}",
            24,
        )
        scores = json.loads(Path("results/scores.json").read_text())
        if (
            scores["door"]["adjusted"]["tp"]
            != self.runs["door"]["summary"]["comparison"]["tp"]
        ):
            raise ValueError(
                "Regenerate benchmark scores before rendering the overview"
            )
        score = scores["held-out"]["adjusted"]
        incorrect = score["false"] + score["duplicates"]
        caption(
            d,
            f"Held-out test    /    {score['tp']} of {score['tp'] + score['missed']} reference crossings matched    ·    {plural(incorrect, 'unmatched prediction')}",
            "Three clips from the same venues. Verify performance against a manual count at your site.",
        )
        return im

    def annotated(self):
        from storeflow.pipeline import annotate
        from storeflow.engine import Config

        run = self.runs["door"]
        cfg = Config(**run["config"])
        for i, row in enumerate(run["frames"]):
            bgr = annotate(self.clips["door"].get(i), row, cfg)
            pic = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            im = Image.new("RGB", S, NAVY)
            im.paste(pic.resize((1184, 666), Image.Resampling.BILINEAR), (48, 0))
            credit(ImageDraw.Draw(im), MARKET)
            yield im


def overview_frame(story, i):
    if i < 70:
        return story.dual(i / 10)
    if i < 190:
        return story.single("door", 16.1 + (i - 70) / 10)
    if i < 300:
        return story.single("queue", 16.9 + (i - 190) / 10)
    if i < 430:
        return story.compare(story.center + (i - 362) * 0.02)
    if i < 530:
        start = story.transition["stopped"] - 3.5
        return story.drill(start + (i - 430) * 0.2)
    return story.end()


def overview(story):
    for i in range(530):
        yield overview_frame(story, i)
    end = story.end()
    for _ in range(60):
        yield end


def main():
    DEST.mkdir(exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    s = Story()
    try:
        s.load_drill()
        if os.getenv("POSTERS_ONLY"):
            for i in [15, 93, 139, 263, 378, 474, 516, 567]:
                overview_frame(s, i).save(DEST / f"check{i}.png")
            return
        encode(
            DEST / "Comparison.mp4",
            (s.compare(s.center + (i - 88) * 0.02) for i in range(160)),
        )
        encode(
            DEST / "Pilot.mp4",
            (
                s.single(key, row["t"], pilot=True)
                for key in ("door", "queue")
                for row in s.runs[key]["frames"]
            ),
        )
        s.compare(s.nearby("door")[-1]["t"]).save(DEST / "Diagnostic.jpg", quality=96)
        encode(DEST / "Entrance.mp4", s.annotated())
        pdf()
        encode(DEST / "StoreFlow.mp4", overview(s))
    finally:
        s.close()
    for filename in ("StoreFlow.mp4", "Comparison.mp4", "Pilot.mp4", "Diagnostic.jpg"):
        shutil.copyfile(DEST / filename, PRIVATE / filename)
    shutil.copyfile(DEST / "door-report.pdf", PRIVATE / "Report.pdf")


if __name__ == "__main__":
    main()
