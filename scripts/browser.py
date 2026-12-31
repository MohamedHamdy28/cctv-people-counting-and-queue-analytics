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
    entrance, checkout = sample("entrance"), sample("checkout")
    carts = sample("carts")
    cameras = (door, queue, entrance, checkout, carts)
    compare, baseline = sample("comparison"), sample("baseline")
    live = sample("live")
    assert not any(d.get("synthetic") for d in (*cameras, baseline, live))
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
        assert page.locator("#cameras button span").evaluate_all(
            "(nodes,n)=>nodes.slice(0,n).every(el=>el.scrollWidth<=el.clientWidth+1)",
            len(cameras),
        )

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

    def check_report(key):
        page.click("#export")
        links = page.locator("#exportList a")
        assert links.evaluate_all("nodes=>nodes.map(a=>a.getAttribute('href'))") == [
            f"sample/{key}-{filename}"
            for filename in ("report.html", "events.csv", "counts.csv", "summary.json")
        ]
        with page.expect_download() as download:
            links.first.click()
        assert (
            download.value.path().read_bytes()
            == (WEB / "sample" / f"{key}-report.html").read_bytes()
        )

    def store_camera(recording, site):
        key = recording["id"]
        page.click(f"[data-id={key}]")
        settled()
        assert page.inner_text("#mode") == "Recorded replay"
        assert page.inner_text("#cameras [aria-pressed=true]") == recording["name"]
        assert site in page.inner_text("#credits")
        assert page.get_attribute("#creditLink", "href") == "CREDITS.txt"
        if key == "carts":
            assert recording["name"] == "Supermarket gate"
            assert recording["duration"] == 62 and recording["fps"] == 6
            assert "6 fps" in page.inner_text("#run")
            assert "Barbara Rezar Grilc" in page.inner_text("#credits")
            assert "CC BY 3.0" in page.inner_text("#credits")
            assert "CC BY 4.0" not in page.inner_text("#credits")
            assert page.locator("#endorsement").is_hidden()
        else:
            assert page.locator("#endorsement").is_visible()
            assert page.inner_text("#endorsement") == (
                "The appearance of U.S. Department of War (DoW) visual information "
                "does not imply or constitute DoW endorsement."
            )
        assert "AI-assisted check" in page.inner_text("#metrics")
        shot(key)
        scrub(recording["duration"])
        frame = recording["frames"][-1]
        expected = (
            [str(frame["queue"]), str(frame["peak"])]
            if key == "checkout"
            else counts_at(recording, recording["duration"])
        )
        assert page.locator(".metric strong").all_inner_texts()[:2] == expected
        if key in ("entrance", "carts"):
            check_guard(recording)
        else:
            assert page.locator("#guardSummary").is_hidden()
            assert page.input_value("#filter") == "all"
        check_report(key)
        page.goto(url.rstrip("/") + f"/?camera={key}&t=0.5")
        settled()
        assert page.get_attribute("#cameras [aria-pressed=true]", "data-id") == key
        assert abs(page.locator("#video").evaluate("v=>v.currentTime") - 0.5) < 0.02

    def check_guard(recording):
        held = [e for e in recording["events"] if e.get("proposed")]
        assert recording["config"]["guard"] and held
        assert len(held) == recording["summary"]["held"]
        frame = recording["frames"][-1]
        total = frame["entries"] + frame["exits"]
        score = recording["summary"]["comparison"]
        assert page.inner_text("#comparisonText") == (
            f"{score['tp']} of {score['tp'] + score['missed']} matched · "
            f"{score['missed']} missed · {score['false'] + score['duplicates']} extra"
        )
        assert total == sum(e["kind"] in ("entry", "exit") for e in recording["events"])
        assert f"{total} predicted" in page.inner_text("#predicted")
        assert page.inner_text("#heldFilter") == f"{len(held)} held for review"
        page.click("#heldFilter")
        assert page.input_value("#filter") == "held"
        assert page.locator(".event").count() == len(held)
        for i in {0, len(held) - 1}:
            event = held[i]
            title = "Held · " + (
                "Along arrow" if event["proposed"] == "entry" else "Against arrow"
            )
            row = page.locator(".event").nth(i)
            assert title in row.inner_text()
            assert event["detail"].split("held for review. ")[-1] in row.inner_text()
            row.click()
            settled()
            assert row.get_attribute("aria-current") == "true"
            assert page.inner_text("#eventBadge") == title
            t = page.locator("#video").evaluate("v=>v.currentTime")
            assert abs(t - event["t"]) < 0.02
            assert page.locator(".metric strong").all_inner_texts()[:2] == counts_at(
                recording, t
            )
            assert f"{total} predicted" in page.inner_text("#predicted")
        page.select_option("#filter", "review")
        assert page.locator(".event").count() == sum(
            e["kind"] == "review" for e in recording["events"]
        )
        page.click("#edit")
        assert page.is_checked("#guard")
        page.check("#steady")
        assert not page.is_checked("#guard")
        page.check("#guard")
        assert not page.is_checked("#steady")
        assert page.is_visible("#laneSettings") and not page.is_checked("#assist")
        page.check("#assist")
        assert page.is_visible("#bandHeight")
        if not page.is_visible("#coordsLine"):
            page.click("summary:has-text('Edit normalized coordinates')")
        page.fill("#coordsLine", "[[0.77,0.6],[0.52,0.6]]")
        page.click("#applyCoords")
        page.fill("#bandHeight", "33")
        with page.expect_download() as saved:
            page.click("#save")
        from_disk = json.loads(saved.value.path().read_text())
        assert from_disk["lane_height"] == 0.33 and from_disk["guard"]
        page.check("#steady")
        assert not page.is_visible("#laneSettings")
        page.check("#guard")
        page.uncheck("#assist")
        conflict = dict(recording["config"], steady=True)
        page.set_input_files(
            "#configFile",
            {
                "name": "conflict.json",
                "mimeType": "application/json",
                "buffer": json.dumps(conflict).encode(),
            },
        )
        page.wait_for_selector('#editStatus:has-text("either Guard or Steady")')
        assert page.is_checked("#guard")
        page.keyboard.press("Escape")

    def upload_profile():
        assert page.is_checked("#standard")
        assert not any(page.is_checked(k) for k in ("#crowd", "#guard", "#steady"))
        assert "make crowd-model" in page.inner_text("#modelHelp")
        page.check("#guard")
        with page.expect_download() as result:
            page.click("#save")
        config = json.loads(result.value.path().read_text())
        assert config["guard"] and not any(
            config.get(k) for k in ("detail", "crowd", "steady")
        )
        page.check("#crowd")
        with page.expect_download() as result:
            page.click("#save")
        profile = result.value.path().read_bytes()
        assert all(json.loads(profile)[k] is True for k in ("detail", "crowd", "guard"))
        page.click("#reset")
        assert page.is_checked("#standard") and not page.is_checked("#crowd")
        page.set_input_files(
            "#configFile",
            {"name": "camera.json", "mimeType": "application/json", "buffer": profile},
        )
        page.wait_for_selector("#crowd:checked")
        assert page.is_checked("#guard")
        page.check("#steady")
        with page.expect_download() as result:
            page.click("#save")
        config = json.loads(result.value.path().read_text())
        assert config["steady"] and not config.get("guard")
        page.check("#standard")
        page.uncheck("#crowd")
        with page.expect_download() as result:
            page.click("#save")
        config = json.loads(result.value.path().read_text())
        assert not any(config.get(k) for k in ("detail", "crowd", "steady", "guard"))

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
    check_report("queue")
    store_camera(entrance, "McChord")
    store_camera(carts, "Ljubljana")
    store_camera(checkout, "Kirtland")
    page.click("#compare")
    page.wait_for_selector("#oldTotals")
    settled()
    adjusted_id = compare.get("camera") or baseline["config"]["id"]
    adjusted = next(c for c in cameras if c["id"] == adjusted_id)
    assert page.locator("#endorsement").is_hidden()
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
        (961, 700),
        (851, 768),
        (768, 1024),
        (721, 900),
        (390, 844),
        (346, 720),
        (320, 700),
    ]:
        page.set_viewport_size({"width": width, "height": height})
        settled()
        verify_width()
        if width == 390:
            shot("mobile")
        if width == 320:
            for key in ("entrance", "checkout", "carts", "queue"):
                page.click(f"[data-id={key}]")
                settled()
                verify_width()
            if analyze:
                page.click("#upload")
                assert page.eval_on_selector(
                    "#editor", "el=>el.scrollWidth<=el.clientWidth"
                )
                page.keyboard.press("Escape")
            page.click("#compare")
            settled()
            verify_width()
            page.click("#health")
            page.wait_for_selector("#timeline button")
            verify_width()
    if analyze:
        page.set_viewport_size({"width": 1366, "height": 768})
        page.click("#replay")
        page.click("[data-id=entrance]")
        settled()
        page.click("#upload")
        page.click("#reset")
        assert not page.is_checked("#coverage")
        assert page.input_value("#initial") == ""
        upload_profile()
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
        assert page.locator("#cameras button").count() == len(cameras) + 1
        assert not any(
            recording["config"].get(k) for k in ("detail", "crowd", "steady", "guard")
        )
        for width in (961, 721, 390, 346, 320):
            page.set_viewport_size({"width": width, "height": 768})
            verify_width()
    assert not errors, errors
    print(
        "Playback, metrics, Guard review, event filters, overlays, calibration, exports, comparison, recovery and viewport checks passed."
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
