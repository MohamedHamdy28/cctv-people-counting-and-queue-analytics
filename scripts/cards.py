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
assert ds["entries"] == 4 and ds["exits"] == 2 and ds["comparison"]["tp"] == 6
assert (
    qs["peak"] == 5
    and qs["peak_t"] == 10.3
    and qs["alerts"] == [{"start": 8.3, "end": 15.6}]
)
assert compare["diff"] == {"iou": [0.3, 0.18]}
assert bs["comparison"]["missed"] == 2 and ds["comparison"]["missed"] == 0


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
    l, t, r, b = tr["box"]
    x, y = project(l, t)
    xx, yy = project(r, b)
    for i, j, u, v in [(x, y, 1, 1), (x, yy, 1, -1), (xx, y, -1, 1), (xx, yy, -1, -1)]:
        pts = [(i, j + 17 * v), (i, j), (i + 17 * u, j)]
        line(pts, 6, NAVY)
        line(pts, 3, color)
    dot((x + xx) / 2, yy, 8, NAVY)
    dot((x + xx) / 2, yy, 4.8, color)


def cover():
    card()
    project, row = panel_frame(queue, 11, (6, 92, 956, 426), (140, 70, 1020, 358))
    assert row["queue"] == 5
    pts = [project(*p) for p in queue["config"]["zone"]]
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).polygon([xy(*pt) for pt in pts], fill=(0, 106, 83, 75))
    canvas.paste(overlay, (0, 0), overlay)
    line(pts + [pts[0]], 7, NAVY)
    line(pts + [pts[0]], 3.5, MINT)
    for tr in row["tracks"]:
        corners(project, tr, MINT)
    finish(
        "Cover",
        "People Counting",
        "& Queue Analytics",
        "CCTV analysis   ·   Synthetic footage",
    )


def crossing():
    card()
    rect(143, 78, 1014, 339, 25, PANEL, "#38626A", 1.7)
    x = lambda t: 350 + t * 37
    for tick in range(0, 21, 5):
        line([(x(tick), 132), (x(tick), 314)], 1.5, "#284B55")
        label(f"{tick} s", x(tick), 354, 24, PALE, 670)
    for y, k, txt, col in [
        (174, "entry", "Entries", MINT),
        (278, "exit", "Exits", WHITE),
    ]:
        label(txt, 194, y, 30, col, 760, "lm")
        line([(x(0), y), (x(20), y)], 2.5, "#47727B")
        for e in door["events"]:
            if e["kind"] != k:
                continue
            u = x(e["t"])
            dot(u, y, 24, PANEL)
            dot(u, y, 20, col)
            s = 1 if k == "entry" else -1
            line([(u - 10 * s, y), (u + 9 * s, y)], 3.5, NAVY)
            line([(u + 2 * s, y - 8), (u + 10 * s, y), (u + 2 * s, y + 8)], 3.5, NAVY)
    finish(
        "Count-check",
        "4 entries, 2 exits",
        "6 of 6 matched",
        "20-second synthetic doorway clip",
    )


def queue_card():
    card()
    rect(143, 78, 1014, 339, 25, PANEL, "#38626A", 1.7)
    x = lambda t: 245 + t * 42
    y = lambda v: 323 - 35 * v
    pts = []
    for frame in queue["frames"]:
        u, v = x(frame["t"]), y(frame["queue"])
        if pts:
            pts.append((u, pts[-1][1]))
        pts.append((u, v))
    draw.polygon([xy(*p) for p in pts], fill="#17504E")
    for n in (0, 3, 5):
        label(str(n), 199, y(n), 27, PALE, 760)
        if n == 3:
            for k in range(245, 1080, 20):
                line([(k, y(n)), (k + 10, y(n))], 2, "#729e9a")
        else:
            line([(x(0), y(n)), (x(20), y(n))], 1.4, "#305861")
    for n in range(0, 21, 5):
        label(f"{n} s", x(n), 362, 24, PALE, 680)
    line(pts, 6, MINT)
    for u in (qs["alerts"][0]["start"], qs["alerts"][0]["end"]):
        dot(x(u), y(queue["frames"][round(u * 10)]["queue"]), 9, WHITE)
    label("Alert active", x((8.3 + 15.6) / 2), 111, 26, WHITE, 760)
    line([(x(8.3), 128), (x(8.3), 115), (x(8.3) + 63, 115)], 2, WHITE)
    line([(x(15.6), 128), (x(15.6), 115), (x(15.6) - 63, 115)], 2, WHITE)
    finish(
        "Checkout",
        "5 people at peak",
        "1 queue alert",
        "Synthetic clip   ·   3+ people for 2 seconds",
    )


def tracking():
    card()
    for data, txt, x in ((base, "Before", 144), (door, "After", 660)):
        project, row = panel_frame(data, 7.4, (253, 93, 693, 393), (x, 77, 495, 337.5))
        line([(project(0.5, 0)[0], 85), (project(0.5, 0)[0], 409)], 6, NAVY)
        line([(project(0.5, 0)[0], 85), (project(0.5, 0)[0], 409)], 3, WHITE)
        for tr in row["tracks"]:
            col = MINT if tr["id"] == 2 else "#FFFFFF"
            corners(project, tr, col)
            l, t, r, b = tr["box"]
            tx, ty = project(0.5 * (l + r), t)
            rect(tx - 31, ty - 38, 62, 35, 7, NAVY)
            label(f"#{tr['id']}", tx, ty - 22, 23, col, 800)
        rect(x + 13, 88, 117, 38, 8, NAVY)
        label(txt, x + 71, 106, 24, WHITE if data is base else MINT)
    finish(
        "Tracking",
        "Missed crossings",
        "2 before, 0 after",
        "Synthetic YOLOX test   ·   Tracker IoU 0.30 → 0.18",
    )


cover()
crossing()
queue_card()
tracking()
