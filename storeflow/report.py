"""Self-contained operator evidence. Local images are embedded, no external fetches."""

from base64 import b64encode
from html import escape
import cv2
from pathlib import Path
from .engine import Config
from .pipeline import annotate, frames, read


def report(data, source, path):
    s = data["summary"]
    cfg = Config(**data["config"])
    rows = data["frames"]
    focus = max(rows, key=lambda f: (f["queue"], f["visible"]))
    sample = data["id"] in ("door", "queue") and not cfg.synthetic
    if sample and data["id"] == "door":
        issue = read(Path("web/sample/comparison.json"))
        focus = min(rows, key=lambda f: abs(f["t"] - issue["t"]))
    im = next(im for t, im, *_ in frames(source) if t >= focus["t"] - 0.00001)
    jpeg = cv2.imencode(
        ".jpg", annotate(im, focus, cfg), [cv2.IMWRITE_JPEG_QUALITY, 88]
    )[1]
    photo = b64encode(jpeg).decode()
    name = escape(cfg.name)
    tag = "Synthetic footage" if cfg.synthetic else "Local recording"
    duration = s["duration"]
    peak = s["peak"]
    description = (
        f"The zone first reached {peak} at {s['peak_t']:.1f} s."
        if peak
        else "No stable presence detected in the zone."
    )
    occupancy = s["occupancy"] if s["occupancy"] is not None else "Unknown"
    audit = s.get("audit", [])
    total = sum(x["count"] == x["predicted"] for x in audit)
    checks = " · ".join(
        f"{r['t']:.1f}s &nbsp; {r['count']} / {r['predicted']}" for r in audit[:12]
    )
    origin = {
        "human": "Operator",
        "renderer": "Renderer",
        "ai-assisted": "AI-assisted visual",
    }[s.get("reference_source", "ai-assisted")]
    audit_text = (
        f"{origin} checks agreed with the zone count at {total} of {len(audit)} times. Reference / measured"
        if audit
        else "No reference labels supplied. Sample both quiet and busy periods and compare against the source before relying on the totals."
    )
    comp = s.get("comparison", {})
    evidence = (
        f"{origin} reference · {comp['tp']} of {comp['ref_entries'] + comp['ref_exits']} passages matched by direction within 1 s. {comp['false'] + comp['duplicates']} extra predictions. Zone mean absolute error {comp['mae']:.3f} people across {comp['samples']} frames."
        if comp
        else "No independent crossing labels. Accuracy remains unverified."
    )
    if "passage_check" in s:
        r = s["passage_check"]
        evidence = f"{origin} reference · {r['tp']} of {r['tp'] + r['missed']} passages matched within 1 s by direction. {r['false'] + r['duplicates']} unmatched predictions."
    note = (
        "Check overlapping paths and the ends of the line. Compare both directions with an independent recording before deploying."
        if sample and data["id"] == "door"
        else "Check zone edges against the busiest interval. Exclude passersby and confirm the hold time before staffing decisions."
    )
    credit = ""
    if sample:
        title = (
            "Elekes Andor · Art Market Budapest 2024 (5)"
            if data["id"] == "door"
            else "Kónya, Boomers &amp; Sieben · Bochum waiting study · 10.34735/ped.2020.2"
        )
        credit = f"<small>Adapted from {title} · CC BY 4.0 · Cropped, blurred and annotated</small>"
        tag = "Masked recording"
    if data["id"] in ("entrance", "checkout"):
        tag = "Masked supermarket recording"
        notice = "The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement."
        author = (
            "Sidney Lee · McChord"
            if data["id"] == "entrance"
            else "Kiana Pearson and Austin J. Prisbrey · Kirtland"
        )
        credit = f"<small>{author} · DVIDS · Adapted public domain recording<br>{notice}</small>"
        note = (
            "Compare the feet on both sides of the gate. Two crossing times are estimated behind carts. This is an interior doorway."
            if data["id"] == "entrance"
            else "The front of the line was already busy when recording began. Check cropped feet and carts. This four-second sample cannot establish wait times."
        )
        if not comp.get("ref_entries") and not comp.get("ref_exits"):
            evidence = f"Zero labeled crossings. {comp['entries'] + comp['exits']} predicted. Crossing recall is undefined. Zone error averaged {comp['mae']:.2f} people across {comp['samples']} samples, including startup."
    if data["id"] == "carts":
        tag = "Masked supermarket recording"
        credit = "<small>Shopping carts · Ljubljana · Barbara Rezar Grilc, Sounds of Changes · CC BY 3.0 · Cropped, blurred and annotated</small>"
        note = "The gate marks the edge of the entry lane. Compare estimated line time with confirmation time. A slow approach can delay the reported event. The strip counts nearby people, including sideways movement."
    if cfg.lane_height is not None:
        note += f" Lane motion supplied {s['lane_estimates']} estimated crossings without a verified person path. These are included in totals. {s['lane_reviews']} other motion flags require review and are excluded. Check estimates for movement by carts and for merged groups."
    timeline = (
        "".join(
            f"<tr><td>{e['t']:.2f} s</td><td>{escape(e['kind'].title())}</td><td>{e['track'] or '—'}</td><td>{escape(e['detail'])}</td></tr>"
            for e in data["events"][:10]
        )
        or '<tr><td colspan="4">No events in the observed interval.</td></tr>'
    )
    coords = " ".join(
        f"{round(650 * f['t'] / duration, 2)},{70 - 60 * f['queue'] / max(peak, 1):.1f}"
        for f in rows
    )
    # Break chart lines at gaps so a missing interval never looks observed.
    series = []
    for i in sorted(set(f["epoch"] for f in rows)):
        points = " ".join(x for x, f in zip(coords.split(), rows) if f["epoch"] == i)
        series.append(
            f'<polyline points="{points}" stroke="#147660" fill="none" stroke-width="3"/>'
        )
    path.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name} · Camera report</title><style>
*{{box-sizing:border-box}}body{{margin:0 auto;background:#eaf2f2;color:#081f27;font:15px/1.45 Arial,sans-serif;max-width:810px}}section{{padding:42px 48px;background:white;margin-bottom:15px}}header,footer,.row{{display:flex;justify-content:space-between;align-items:center;gap:10px}}header{{border-bottom:2px solid #12624c;padding-bottom:12px}}header b{{font-size:20px}}small,footer{{color:#456269;font-size:12px}}h1{{font-size:34px;line-height:1.12;letter-spacing:-1px;margin:26px 0 8px;overflow-wrap:anywhere}}h2{{font-size:18px;margin:20px 0 5px}}p{{margin:6px 0 12px}}.row{{background:#081f27;color:white;border-radius:12px;padding:16px 22px;margin:20px 0;flex-wrap:wrap}}strong{{display:block;font-size:28px;color:#7bebc6}}img{{width:100%;display:block;border-radius:10px;max-height:375px;object-fit:contain;background:#081f27}}table{{width:100%;border-collapse:collapse;font-size:13px;text-align:left}}th,td{{padding:8px 5px;border-bottom:1px solid #d3e1df}}th{{color:#216754}}aside{{background:#e5f9f3;padding:14px 18px;margin:18px 0;border-left:3px solid #168064}}footer{{margin-top:24px;border-top:1px solid #bdd2d2;padding-top:10px}}svg{{width:100%;background:#f2f7f7}}@page{{size:A4;margin:0}}@media print{{body{{background:white;print-color-adjust:exact;-webkit-print-color-adjust:exact}}section{{break-after:page;margin:0;padding:30px 45px}}section:last-child{{break-after:auto;font-size:14px}}th,td{{padding:6px 5px}}footer{{margin-top:14px}}aside{{margin:12px 0}}}}@media screen and (max-width:600px){{section{{padding:18px}}.row div{{width:42%}}h1{{font-size:26px}}td{{overflow-wrap:anywhere}}}}
</style><section><header><b>StoreFlow</b><span>{tag} &nbsp; / &nbsp; Operator report</span></header>
<h1>{name}</h1><small>Run {escape(data["id"])} &nbsp; · &nbsp; 0–{duration:.1f} s &nbsp; · &nbsp; {s["frames"]} frames</small>
<div class="row"><div>Entries<strong>{s["entries"]}</strong></div><div>Exits<strong>{s["exits"]}</strong></div><div>Zone peak<strong>{peak}</strong></div><div>Alerts<strong>{len(s["alerts"])}</strong></div></div>
<img src="data:image/jpeg;base64,{photo}" alt="Tracked camera evidence"><small>Evidence at {focus["t"]:.1f} s &nbsp; · &nbsp; Temporary IDs and direction of entry</small>
<h2>When did the area fill up?</h2><p>{description} The count stayed at or above {cfg.threshold} for {s["above"]:.1f} s in total. Alerts require {cfg.hold:g} consecutive seconds.</p>
<svg viewBox="0 0 650 80" role="img" aria-label="Zone count over time">{"".join(series)}</svg>
<footer><span>0 s &nbsp; / &nbsp; Zone count · people</span><span>{duration:.1f} s &nbsp; · &nbsp; 01 / 02</span></footer></section>
<section><header><b>StoreFlow</b><span>{tag} &nbsp; / &nbsp; Count review</span></header>
<h1>What needs review?</h1><p>{s["reviews"]} review flags · {s["missing_s"]:.2f} s of detected gaps · End occupancy {occupancy}</p>
<table><tr><th>Time</th><th>Event</th><th>ID</th><th>Evidence</th></tr>{timeline}</table>
<small>First {min(10, len(data["events"]))} of {len(data["events"])} events. The full CSV includes clip times.</small>
<h2>Count check</h2><p>{evidence}</p><p>{audit_text}</p><small>{checks}</small>
<aside><b>Next test</b><br>{note}</aside>
<h2>Camera and method</h2><p>{data["width"]} × {data["height"]} · {data["fps"]:.2f} fps average · {escape(s["model"])} on CPU · {"Motion gate and " if cfg.crowd else ""}Association IoU {cfg.iou:g}. Confirm after {cfg.confirm} sightings. {"Sustained transitions required. " if cfg.steady else ""}{f"Guard held {s['held']} proposed crossings for review. " if cfg.guard else ""}Zone entry / exit persistence {cfg.enter_s:g} / {cfg.exit_s:g} s.</p>
<p>Crossings are passages, including repeat visits. The zone measures presence. Waiting time is unknown. A gap invalidates occupancy. Occlusion, poor light and blind spots can hide movement.</p>{credit}
<footer><span>Observed {s["observed_s"]:.1f} s between frames · {tag}</span><span>02 / 02</span></footer></section></html>""")


if __name__ == "__main__":
    for name in ("door", "queue"):
        root = Path("web/sample")
        report(
            read(root / f"{name}.json"),
            root / f"{name}.mp4",
            root / f"{name}-report.html",
        )
