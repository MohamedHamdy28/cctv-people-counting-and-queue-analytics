"""Exercise the real web app, optionally writing portfolio screenshots.

From the project root after installing Python Playwright and Chromium:
    python scripts/browser.py --capture
    python scripts/browser.py --url http://127.0.0.1:8009/ --analyze

The second command expects a running local API with a downloaded model.
"""

import argparse
import csv
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Thread

from playwright.sync_api import sync_playwright

WEB = Path("web")
IMAGES = Path("docs/images")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@contextmanager
def server(url):
    if url:
        yield url
        return
    handler = partial(Quiet, directory=str(WEB))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}/"
        finally:
            http.shutdown()
            thread.join()


def check(page, url, capture, analyze):
    def sample(name):
        return json.loads((WEB / "sample" / f"{name}.json").read_text())

    def counts_at(data, t):
        frame = next(f for f in reversed(data["frames"]) if f["t"] <= t + 1e-5)
        return [str(frame[k]) for k in ("entries", "exits")]

    door, queue = sample("door"), sample("queue")
    compare, baseline = sample("comparison"), sample("baseline")
    live = sample("live")
    assert not any(d.get("synthetic") for d in (door, queue, baseline, live))
    page.set_default_timeout(45000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "console",
        lambda m: errors.append(m.text) if m.type == "error" else None,
    )

    def settled():
        page.wait_for_function(
            """() => !document.getElementById('play').disabled &&
            !document.getElementById('video').seeking &&
            document.getElementById('video').readyState >= 2"""
        )
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(100)

    def verify_width():
        assert page.evaluate(
            "getComputedStyle(document.documentElement).getPropertyValue('--base').trim() === '#081f27'"
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def shot(name):
        verify_width()
        if capture:
            IMAGES.mkdir(parents=True, exist_ok=True)
            page.wait_for_selector("#message", state="hidden")
            page.mouse.move(2, 2)
            page.wait_for_timeout(200)
            page.screenshot(path=IMAGES / f"{name}.png", full_page=True)

    def scrub(t):
        page.locator("#scrub").evaluate(
            "(e,t)=>{e.value=t;e.dispatchEvent(new Event('input'))}", t
        )
        settled()
        assert abs(page.locator("#video").evaluate("v=>v.currentTime") - t) < 0.02

    def geometry():
        page.click("#edit")
        bounds = page.locator("#geometry").bounding_box()
        w, h = bounds["width"], bounds["height"]

        def point(x, y):
            page.mouse.click(bounds["x"] + x * w, bounds["y"] + y * h)

        page.click("#drawLine")
        point(0.5, 0.25)
        point(0.5, 0.75)
        page.click("#flip")
        page.click("#drawZone")
        for x, y in [(0.25, 0.25), (0.65, 0.25), (0.65, 0.75), (0.25, 0.75)]:
            point(x, y)
        page.click("#drawZone")
        with page.expect_download() as result:
            page.click("#save")
        calibration = json.loads(result.value.path().read_text())
        assert len(calibration["line"]) == 2 and len(calibration["zone"]) == 4
        assert calibration["line"][0][1] > calibration["line"][1][1]
        page.click("#remember")
        page.click("#edit")
        assert json.loads(page.input_value("#coordsLine")) == calibration["line"]
        page.click("#editor details summary")
        page.fill("#coordsZone", "[[0,0],[1,1],[1,0],[0,1]]")
        page.click("#applyCoords")
        assert page.text_content("#editStatus")
        page.click("#reset")
        page.keyboard.press("Escape")

    page.goto(url)
    settled()
    assert page.inner_text("#mode") == "Recorded replay"
    assert "Elekes Andor" in page.inner_text("#credits")
    assert page.request.get(url.rstrip("/") + "/CREDITS.txt").ok
    shot("dashboard")
    scrub(0)
    page.select_option("#speed", "1.5")
    page.click("#play")
    page.wait_for_function("document.getElementById('video').paused === false")
    page.wait_for_timeout(360)
    page.click("#play")
    assert page.locator("#video").evaluate("v=>v.paused && v.playbackRate===1.5")
    page.select_option("#speed", "1")
    scrub(door["duration"])
    with (WEB / "sample/door-events.csv").open() as file:
        kinds = [e["kind"] for e in csv.DictReader(file)]
    expected = [str(kinds.count(kind)) for kind in ("entry", "exit")]
    assert page.locator(".metric strong").all_inner_texts()[:2] == expected
    scrub(0)
    assert page.locator(".metric strong").all_inner_texts()[:2] == counts_at(door, 0)
    kind = next(e["kind"] for e in door["events"] if e["kind"] in ("entry", "exit"))
    page.select_option("#filter", kind)
    assert page.locator(".event").count() == kinds.count(kind)
    page.locator(".event").first.click()
    settled()
    label = "Along arrow" if kind == "entry" else "Against arrow"
    assert label in page.inner_text("#eventBadge")
    page.click("#overlays")
    page.click("#clean")
    assert not page.is_checked("#showBoxes")
    page.click("#clean")
    assert page.is_checked("#showScores")
    page.uncheck("#showScores")
    page.keyboard.press("Escape")
    geometry()
    page.click("[data-id=queue]")
    settled()
    assert "Kónya" in page.inner_text("#credits")
    assert page.locator(".metric strong").nth(1).inner_text() == str(
        queue["frames"][-1]["peak"]
    )
    shot("waiting-area")
    page.select_option("#filter", "zone")
    zone_events = [e for e in queue["events"] if e["kind"] in ("alert", "clear")]
    assert page.locator(".event").count() == len(zone_events)
    if zone_events:
        page.locator(".event").first.click()
        settled()
        assert "Alert active" in page.text_content("#metrics")
    else:
        assert "No matching" in page.inner_text("#events")
    page.click("#export")
    with page.expect_download() as download:
        page.locator("#exportList a").first.click()
    assert (
        download.value.path().read_bytes()
        == (WEB / "sample/queue-report.html").read_bytes()
    )
    page.click("#compare")
    page.wait_for_selector("#oldTotals")
    settled()
    adjusted_id = compare.get("camera") or baseline["config"]["id"]
    adjusted = queue if adjusted_id == "queue" else door
    # Show the first frame where the reported discrepancy is visible in running totals.
    evidence = next(
        (
            frame["t"]
            for frame in adjusted["frames"]
            if compare["t"] <= frame["t"] <= compare["t"] + 1
            and counts_at(baseline, frame["t"]) != counts_at(adjusted, frame["t"])
        ),
        compare["t"],
    )
    scrub(evidence)
    shot("comparison")
    page.click("#review summary")
    assert page.locator("#review pre").count() == 2
    page.click("#dispute")
    settled()
    for element, record in [("#oldTotals", baseline), ("#newTotals", adjusted)]:
        assert page.inner_text(element) == " / ".join(counts_at(record, compare["t"]))
    assert all(
        str(compare[k]) in page.inner_text("#review table")
        for k in ("baseline", "adjusted")
        if compare.get(k) is not None
    )
    page.click("#health")
    page.wait_for_selector("#timeline button")
    assert page.inner_text("#mode") == "RTSP loopback replay"
    gap = next((i, e) for i, e in enumerate(live["timeline"]) if e["kind"] == "gap")
    back = next(
        (i, e)
        for i, e in enumerate(live["timeline"])
        if e["kind"] == "recovery"
        and e["t"] > gap[1]["t"]
        and e["camera"] == gap[1]["camera"]
    )
    offline = gap[1]["camera"]
    other = "queue" if offline == "door" else "door"
    page.locator("#timeline button").nth(gap[0]).click()
    assert page.locator(f"#{offline}Missing").is_visible()
    stills = [
        s["t"]
        for s in live["cameras"][other]["sprites"]
        if gap[1]["t"] < s["t"] < back[1]["t"]
    ]
    page.locator("#healthTime").evaluate(
        """(e,t)=>{e.value=t;e.dispatchEvent(new Event('input'))}""",
        stills[len(stills) // 2] + 0.02,
    )
    assert page.locator(f"#{other}Sprite").is_visible()
    assert page.locator(f"#{offline}Missing").is_visible()
    shot("recovery")
    page.locator("#timeline button").nth(back[0]).click()
    assert page.inner_text(f"#{offline}State") == "Online"
    page.click("#replay")
    settled()
    page.click("[data-id=door]")
    settled()
    for width, height in [
        (1366, 768),
        (1024, 768),
        (768, 1024),
        (390, 844),
        (320, 700),
    ]:
        page.set_viewport_size({"width": width, "height": height})
        settled()
        verify_width()
        if width == 390:
            shot("mobile")
        if width == 320:
            page.click("[data-id=queue]")
            settled()
            verify_width()
            page.click("#compare")
            settled()
            verify_width()
            page.click("#health")
            page.wait_for_selector("#timeline button")
            verify_width()
    if analyze:
        page.set_viewport_size({"width": 1366, "height": 768})
        page.click("#replay")
        page.click("[data-id=door]")
        settled()
        page.click("#upload")
        page.click("#reset")
        assert not page.is_checked("#coverage")
        assert page.input_value("#initial") == ""
        # A short, silent excerpt keeps optional inference bounded.
        start = next(e["t"] for e in door["events"] if e["kind"] in ("entry", "exit"))
        start = max(0, min(start - 1, door["duration"] - 2))
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "clip.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-ss",
                    str(start),
                    "-i",
                    str(WEB / "sample/door.mp4"),
                    "-t",
                    "2",
                    "-an",
                    "-threads",
                    "1",
                    "-c:v",
                    "libx264",
                    str(clip),
                ],
                check=True,
            )
            page.set_input_files(
                "#clip",
                {
                    "name": "clip.mp4",
                    "mimeType": "video/mp4",
                    "buffer": clip.read_bytes(),
                },
            )
        assert not page.is_checked("#syntheticInput")
        page.click("#submit")
        page.wait_for_function(
            """() => !document.getElementById('editor').open ||
                     !document.getElementById('submit').disabled""",
            timeout=240000,
        )
        assert not page.locator("#editor").is_visible(), page.inner_text("#editStatus")
        settled()
        run_id = page.locator("#cameras [aria-pressed=true]").get_attribute("data-id")
        recording = page.request.get(
            url.rstrip("/") + "/api/v1/runs/" + run_id + "/replay"
        ).json()
        scrub(recording["duration"])
        assert page.locator(".metric strong").all_inner_texts()[:2] == counts_at(
            recording, recording["duration"]
        )
        assert page.inner_text("#mode") == "Local recording"
        assert page.locator("#credits").is_hidden()
        assert "Unknown" in page.inner_text("#metrics")
        assert page.locator("#cameras button").count() == 3
    assert not errors, errors
    print(
        "Playback, metrics, event filters, overlays, calibration, exports, comparison, recovery and viewport checks passed."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw, server(args.url) as base:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            tab = browser.new_page(viewport={"width": 1440, "height": 960})
            check(tab, base, args.capture, args.analyze)
        finally:
            browser.close()
