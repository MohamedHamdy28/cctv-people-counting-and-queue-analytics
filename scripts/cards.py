"""Render four gallery cards from final measurements and decoded frames."""

from pathlib import Path
import os
import json
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT
SAMPLE = REPO / "web/sample"
OUT = Path(os.getenv("STOREFLOW_HANDOFF", "../StoreFlow-media"))
OUT.mkdir(exist_ok=True)
S = 2
NAVY = "#081F27"
MINT = "#7BEBC6"
PALE = "#BDD2D2"
WHITE = "#FFFFFF"
LINE = "#30535C"
PANEL = "#0C2C35"
AMBER = "#FFC579"
FONT = REPO / "web/fonts/Manrope.ttf"


def load(name):
    return json.loads((SAMPLE / f"{name}.json").read_text())


door, queue, base, compare = map(load, ("door", "queue", "baseline", "comparison"))
ds, qs, bs = (s["summary"] for s in (door, queue, base))
assert compare["diff"] == {"iou": [0.45, 0.30]}
assert not any(run["synthetic"] for run in (door, queue, base))


def q(a):
    return round(S * a)


def xy(*args):
    return tuple(q(i) for i in args)


@lru_cache(80)
def face(size, weight=800):
    f = ImageFont.truetype(str(FONT), q(size))
    f.set_variation_by_axes([weight])
    return f


def label(text, x, y, size, color=WHITE, weight=800, anchor="mm", maxwidth=1100):
    f = face(size, weight)
    while f.getlength(text) > q(maxwidth):
        size -= 1
        f = face(size, weight)
    draw.text(xy(x, y), text, font=f, fill=color, anchor=anchor)


def line(points, width=2, color=LINE):
    draw.line([xy(*a) for a in points], color, width=q(width), joint="curve")


def dot(x, y, r, color=MINT):
    draw.ellipse(xy(x - r, y - r, x + r, y + r), fill=color)


def rect(x, y, w, h, r=16, color=PANEL, outline=None, lw=1):
    draw.rounded_rectangle(
        xy(x, y, x + w, y + h), radius=q(r), fill=color, outline=outline, width=q(lw)
    )


def card():
    global canvas, draw
    # Light pool behind the top figure, quiet flat lower half for typography.
    y, x = np.ogrid[:1000, :1300]
    a = np.exp(-(((x - 650) / 490) ** 2 + ((y - 205) / 250) ** 2))
    bg = (np.array([8, 31, 39]) + a[..., None] * np.array([16, 42, 42])).astype(
        np.uint8
    )
    canvas = Image.fromarray(bg).resize((q(1300), q(1000)), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(canvas)
    for i in range(15):
        for x in (64, 88, 112, 1188, 1212, 1236):
            dot(x, 90 + 24 * i, 1.65, "#305960")


def finish(name, a, b, c):
    label(a, 650, 550, 110, WHITE, 800, maxwidth=1035)
    label(b, 650, 690, 109, MINT, 800, maxwidth=1050)
    label(c, 650, 846, 38, PALE, 620, maxwidth=1020)
    if name in ("Tracking", "Cover"):
        label(
            "Adapted from Elekes Andor   ·   Art Market Budapest 2024 (5)   ·   CC BY 4.0",
            650,
            923,
            21,
            PALE,
            560,
        )
    out = canvas.resize((1300, 1000), Image.Resampling.LANCZOS)
    out.save(OUT / f"{name}.png")


def panel_frame(data, t, crop, area):
    cap = cv2.VideoCapture(str(REPO / "web" / data["video"]))
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * data["fps"])))
    ok, frame = cap.read()
    cap.release()
    assert ok
    img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    x, y, w, h = area
    a, b, c, d = crop
    cropimg = img.crop(crop).resize(xy(w, h), Image.Resampling.LANCZOS)
    mask = Image.new("L", cropimg.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, q(w) - 1, q(h) - 1), q(24), 255)
    canvas.paste(cropimg, xy(x, y), mask)
    rect(x, y, w, h, 24, None, "#457078", 1.6)

    def project(u, v):
        return (x + w * (u * 960 - a) / (c - a), y + h * (v * 540 - b) / (d - b))

    return project, data["frames"][round(t * 10)]


def corners(project, tr, color):
    left, t, r, b = tr["box"]
    x, y = project(left, t)
    xx, yy = project(r, b)
    for i, j, u, v in [(x, y, 1, 1), (x, yy, 1, -1), (xx, y, -1, 1), (xx, yy, -1, -1)]:
        pts = [(i, j + 17 * v), (i, j), (i + 17 * u, j)]
        line(pts, 6, NAVY)
        line(pts, 3, color)
    dot((x + xx) / 2, yy, 8, NAVY)
    dot((x + xx) / 2, yy, 4.8, color)


def cover():
    card()
    project, row = panel_frame(door, 21.5, (55, 70, 935, 379), (140, 70, 1020, 358))
    x = project(0.65, 0)[0]
    line([(x, 85), (x, 414)], 9, NAVY)
    line([(x, 85), (x, 414)], 5, MINT)
    for tr in row["tracks"]:
        if within(tr, (55, 70, 935, 379)):
            corners(project, tr, MINT)
    rect(174, 96, 224, 62, 12, NAVY)
    label(f"{row['entries']} in    /    {row['exits']} out", 286, 126, 30, MINT)
    finish(
        "Cover",
        "People Counting",
        "& Queue Analytics",
        "Real footage   ·   Local video analysis",
    )


def within(tr, crop):
    x, y, r, b = tr["box"]
    a, c, h, w = crop
    return a < x * 960 < r * 960 < h and c < y * 540 < b * 540 < w


def crossing():
    card()
    rect(143, 78, 1014, 339, 25, PANEL, "#38626A", 1.7)

    def x(t):
        return 335 + t * 25

    for tick in range(0, 31, 5):
        line([(x(tick), 130), (x(tick), 314)], 1.5, "#284B55")
        label(f"{tick} s", x(tick), 358, 24, PALE, 670)
    for y, k, title, col in [
        (170, "entry", "Right", MINT),
        (276, "exit", "Left", WHITE),
    ]:
        label(title, 194, y, 29, col, 760, "lm")
        line([(x(0), y), (x(30), y)], 2.5, "#47727B")
        events = [e for e in door["events"] if e["kind"] == k]
        for i, e in enumerate(events):
            u = x(e["t"])
            dy = (
                -16
                if i + 1 < len(events) and events[i + 1]["t"] - e["t"] < 1
                else 16
                if i and e["t"] - events[i - 1]["t"] < 1
                else 0
            )
            dot(u, y + dy, 15, NAVY)
            dot(u, y + dy, 12, col)
    m = ds["comparison"]
    finish(
        "Count-check",
        f"{ds['entries']} right, {ds['exits']} left",
        f"{m['tp']} of {m['tp'] + m['missed']} matched",
        "Market passage   ·   30 seconds   ·   AI-assisted labels",
    )


def queue_card():
    card()
    rect(143, 78, 1014, 339, 25, PANEL, "#38626A", 1.7)

    def x(t):
        return 240 + t * 30

    def y(v):
        return 320 - 18 * v

    pts = []
    for frame in queue["frames"]:
        u, v = x(frame["t"]), y(frame["queue"])
        if pts:
            pts.append((u, pts[-1][1]))
        pts.append((u, v))
    draw.polygon([xy(*p) for p in pts + [(x(28), 320)]], fill="#17504E")
    for n in (0, 5, 10):
        label(str(n), 191, y(n), 27, PALE, 760)
        if n == 5:
            for k in range(240, 1080, 20):
                line([(k, y(n)), (k + 10, y(n))], 2, "#729e9a")
        else:
            line([(x(0), y(n)), (x(28), y(n))], 1.4, "#305861")
    for n in range(0, 29, 7):
        label(f"{n} s", x(n), 365, 24, PALE, 680)
    line(pts, 6, MINT)
    a = qs["alerts"][0]["start"]
    line([(x(a), 120), (x(a), 318)], 3, WHITE)
    dot(x(a), y(queue["frames"][round(a * 10)]["queue"]), 9, WHITE)
    label(f"Alert at {a:.1f} s", x(a) - 25, 115, 30, WHITE, 760, "rm")
    label("Waiting area", 240, 190, 31, PALE, 660, "lm")
    finish(
        "Waiting-area",
        f"{qs['peak']} at peak",
        "1 queue alert",
        "5+ for 2 seconds   ·   Visual peak of 10",
    )


def tracking():
    card()
    for data, title, x in ((base, "Before", 144), (door, "After", 660)):
        crop = (375, 24, 903, 384)
        project, row = panel_frame(data, 3.9, crop, (x, 77, 495, 337.5))
        u = project(0.65, 0)[0]
        line([(u, 85), (u, 409)], 7, NAVY)
        line([(u, 85), (u, 409)], 3, MINT)
        for tr in row["tracks"]:
            if not within(tr, crop):
                continue
            corners(project, tr, MINT)
        rect(x + 14, 93, 143, 47, 9, NAVY)
        label(title, x + 86, 116, 26, WHITE if data is base else MINT)
        rect(x + 14, 350, 168, 46, 8, NAVY)
        label(f"{row['entries']} of 2", x + 98, 372, 26, MINT)
    finish(
        "Tracking",
        "Missed crossings",
        f"{bs['comparison']['missed']} before, {ds['comparison']['missed']} after",
        "YOLOX-Tiny   ·   30 s clip   ·   IoU 0.45 → 0.30",
    )


cover()
crossing()
queue_card()
tracking()
