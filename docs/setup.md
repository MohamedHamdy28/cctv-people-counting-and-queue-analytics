# Set up a camera pilot

## Start with the replay

Use the full clone or extract the replay ZIP. Run `make demo` or `python3 scripts/serve.py demo` at its root and visit [the local dashboard](http://127.0.0.1:9000/). The server exposes only the bundled web directory on loopback. It needs Python 3.10+ and a browser with H.264 support. No uploads are available here. Use the timeline to seek, the overlay menu to show anchors, IDs and tracks, and the event filter to isolate entries or alerts. Playback and seeking read stored results. Saved geometry applies to the next analysis.

## Fresh inference

The tested environment was Linux x86-64, Python 3.12, CPU-only ONNX Runtime and FFmpeg with libx264. Use a fresh directory on a trusted computer. FFmpeg and ffprobe on PATH are required for the simulator and portfolio, while native MP4 analysis uses PyAV. Use the full clone for everything below.

```sh
make setup PYTHON=python3.12
make test
# Review NOTICES.md before downloading the separate 20 MB asset.
make model
make analyze INPUT=web/sample/door.mp4 CONFIG=configs/door.json
make api
```

The model command verifies a pinned SHA-256. If the download is unavailable, place a permitted copy from the same release under `models/yolox_tiny.onnx` and rerun the check. Analysis fails explicitly on a missing or mismatched model. Without the model the inference integration test skips. With the model, `make test` also exercises a real 300-frame upload through the local server, API persistence and decoding.

The API uses [the same address](http://127.0.0.1:9000/) as the static app. Stop the static server first or choose a different port with `make api PORT=9010`. Use **Analyze** for a local MP4. File size is capped at 512 MiB and decoded resolution at 4K. The pilot accepts up to 600 seconds and 36,000 frames. It reads frames in presentation order, normalizes timestamps to the first frame, skips repeated or decreasing timestamps and scales the long edge to at most 1280 pixels. No deliberate subsampling. Silent H.264 outputs preserve frame timestamps on a 90 kHz clock. Media time jumps larger than both one second and three average frame periods break continuity. A still image encoded with fresh timestamps can look valid. A gap with missing timestamps cannot always be detected.

### Calibrate before measuring

1. Use a fixed, level view of the approach and departure on both sides of the door. Keep feet in view. Avoid placing the line behind a post or in the busiest part of a queue.
2. In **Calibrate** draw two line endpoints, then select **Flip entry** until the arrow points into the store. Draw a simple polygon around the waiting area and close it. Drag the vertices or edit normalized coordinates. Save and reload a JSON file. Each camera keeps separate settings. Check the arrow again if the video is cropped, rotated or mirrored.
3. Set an alert threshold and a hold time that reflect actual staff decisions. Count people in the zone at busy and quiet timestamps. A boundary beside a walkway can include passersby. Keep starting occupancy unknown unless the starting headcount and coverage of all entrances are established.
4. Save private settings under `private/`. Run `make analyze INPUT=inputs/store.mp4 CONFIG=private/site.json` or use the local API. IDs apply only to one run, camera and tracking epoch. Entries and exits count passages and can include repeated visits. Never add overlapping camera totals.

[Configuration schema](../configs/schema.json) · [Example one-camera pilot](../configs/pilot.json) · [Market passage demo](../configs/door.json) · [Waiting area demo](../configs/queue.json)

| Field | Meaning |
|---|---|
| id, name, synthetic | Stable camera key, display name and source disclosure. Set synthetic to false for site footage. |
| line, zone | Normalized [x,y] pairs from upper left. A positive signed cross product relative to the directed segment defines the entry side. |
| confidence, low, scale | Minimum score to start a track, lower continuation score, and longest image side before padding to the fixed 416 tensor. Reducing scale changes detail, not tensor cost. |
| iou, max_missed, confirm | Minimum predicted box overlap, tolerated missed frames and required sightings. Changing frame rate changes the time represented by missed frames. |
| anchor, deadband | Vertical fraction of the box at horizontal center, then signed distance tolerance in normalized image space. A full value of 1 uses the feet. |
| enter_s, exit_s | Zone persistence. A recently lost track can contribute to the zone briefly while it is excluded from visible count. |
| threshold, hold | Minimum zone presence and consecutive seconds to open an alert. Dropping below clears and rearms it. An interval with a null end was active when recording stopped. |
| coverage, initial | Whether all entrances are covered and starting headcount. Unknown or impossible occupancy stays unknown. Raw counts remain available. |

## Check counts independently

Each pilot produces `outputs/<id>/` with video.mp4, annotated.mp4, replay.json, events.csv, counts.csv, summary.json, review.csv and report.html. Open the clean recording first, enter the visible zone count at each requested timestamp in the blank **observed** column of review.csv, then run the following command with your printed run ID.

```sh
.venv/bin/python -m storeflow.review RUN_ID outputs/RUN_ID/review.csv
```

This updates the report, summary and database, leaving event totals intact. A second option is to pass a local JSON file as the final argument. Use `{"source":"human","queue":[{"t":0.0,"count":0}],"crossings":[{"t":3.5,"kind":"entry"}]}`. Use exact sample times from counts.csv. Omit crossings unless you labeled all passages in the clip. Set source explicitly to human, ai-assisted or renderer to identify provenance. For an already annotated recording use `.venv/bin/python -m storeflow.pipeline inputs/store.mp4 --config private/site.json --reference private/check.json`. Quoted CSV fields that could start spreadsheet formulas are prefixed with an apostrophe.

## Reproduce and clean up

| Command | Outcome |
|---|---|
| `make crowd-model` / `make crowd INPUT=web/sample/checkout.mp4 CONFIG=configs/checkout.json` | Verify the 101 MB YOLOX-M download, then analyze an authorized recording. The alternate `make steady` command adds persistence. Live and IoU-only diagnosis use the original profile. |
| `make evaluate-crowd` | With both models installed, rerun every clip and rebuild the [profile comparison](crowd.md). |
| `make evaluate` | Run pixel inference on six supplied clips, regenerate paired measurements, replay and charts. Several minutes on CPU. `.venv/bin/python -m storeflow.evaluate` can reuse a local detection cache keyed by video and model digests, scale and low threshold. |
| `make diagnose` | Reproduce the market passage diagnosis with the clean clip and supplied reference. [Custom diagnosis](diagnosis.md) |
| `make live-demo` / `make failure-demo` / `make stuck-demo` | Run independent loopback publishers, interrupt one, or suspend the source socket. Use `make api` in a second terminal to monitor. [Details](live.md) |
| `make guard INPUT=web/sample/entrance.mp4 CONFIG=configs/entrance.json` | Apply YOLOX-M and motion tracking with recorded crossing verification. Run `make crowd-model` first. Review events are excluded from the totals. |
| `make evaluate-lane` | Rerun the 15 public Guard pairs and score two single-file aisles, the elevated supermarket doorway and its sidewalk. [Cached or fresh](lane.md#reproduce). |
| `make evaluate-guard` | Compare Crowd and Guard on 15 public recordings. Reuse matching detector caches or run the detector on any missing inputs. See the [reproduction guide](guard.md). |
| `make portfolio` | Build five silent MP4s, two PDFs and a diagnostic still under ignored release/. A media selection and four 1300 × 1000 gallery cards go to a sibling StoreFlow-media directory. Set STOREFLOW_HANDOFF to choose the separate destination. |
| `make stop` / `make clean` | Signal only this working tree’s servers and monitor to stop. Clean also clears the sample detection caches. Private evidence and weights are retained. |

For the optional media and UI checks, install `.venv/bin/python -m pip install -r requirements-media.txt` and Chromium on PATH. Run `.venv/bin/python scripts/browser.py` for the UI checks or add `--capture` to refresh screenshots. Test an upload against a running API via `.venv/bin/python scripts/browser.py --url http://127.0.0.1:9000/ --analyze`. The media build uses the published event story. If you change the fixtures or rerun the timed interruption, verify all captions and time windows before sharing new exports.

## Docker

The optional container serves recordings and the local API. The native commands above cover RTSP simulation. Download the verified model on the host. Make only the model directory and file readable by UID 10001. The example publishes to loopback. Do not expose this unauthenticated service to the internet.

```sh
docker build -t storeflow:local .
docker run --rm -p 127.0.0.1:9000:9000 \
  --mount type=bind,src="$PWD/models",dst=/app/models,readonly storeflow:local
```

Container outputs are temporary unless you mount a writable volume at /app/outputs. Docker smoke testing used a temporary BuildKit CA secret for the Cloud proxy during pip install. No proxy certificate, secret, footage from a site or model is stored in the image source.

### Distribution

Run `python3 scripts/package.py` after the media build to generate the two ZIPs and checksums. After the full recording benchmark, add `--boxes` to include the numeric detector outputs in Measurements.zip. Use `sha256sum -c SHA256SUMS.txt` from the download directory. The public demo links use an isolated Git tag, `storeflow-media-5`, so a shallow clone of the application does not require the release archive. The manual attachment workflow is scoped to this release, validates the immutable file set and never replaces existing assets.
