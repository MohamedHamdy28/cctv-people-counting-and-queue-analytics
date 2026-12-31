# What happens when a camera goes offline?

Open **Stream health** in the bundled replay and select **Gap detected**. The market passage has no frame while the outdoor waiting area continues to update. Select **First frame back** to see tracking start again. Confirmed crossings survive the outage. Anyone who crossed during the gap is unobserved.

The two fixed views come from separate real recordings. They show different places and times. The drill pairs them to test two simultaneous feeds. Neither view covers an entire site, so occupancy is unknown throughout. At a fully covered site, losing a feed invalidates the previous occupancy estimate until an operator supplies a fresh headcount.

[Measured throughput and interruption timeline](../results/live.md) · [Per-frame trace](../web/sample/live.json) · [Stalled source test](../results/live-stuck.json)

## Recording credits

- **Market passage** uses [Art Market Budapest 2024 (5)](https://commons.wikimedia.org/wiki/File:Art_Market_Budapest_2024_%285%29.ogg) by Elekes Andor.
- **Waiting area** uses [Waiting and walking with strangers](https://doi.org/10.34735/ped.2020.2) by Krisztina Kónya, Ann Katrin Boomers and Anna Sieben, from the [Pedestrian Dynamics Data Archive](https://ped.fz-juelich.de/da/doku.php?id=waiting_with_strangers). Participants waited outside a university building in Bochum. The zone measures the size of the waiting group. It cannot establish purchase intent or service times.

Both recordings are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The excerpts were cropped, muted, filtered for privacy, resampled and retimed for this test. The replay includes reduced still frames. Preserve [the recording credits](../web/CREDITS.txt) with reused footage.

## Reproduce the drill

After setup and model verification, use a local shell at the project root. The simulator supports Linux and macOS on x86-64 or ARM64. It requires FFmpeg and ffprobe on PATH, with the libx264 encoder available. First use fetches [MediaMTX v1.15.6](https://github.com/bluenviron/mediamtx/releases/tag/v1.15.6), approximately 25 MB. StoreFlow verifies the archive SHA-256 against a pinned digest before extracting its binary and [MIT license](https://github.com/bluenviron/mediamtx/blob/v1.15.6/LICENSE) into a temporary directory. Neither binary nor archive is bundled here.

```sh
# Two local publishers, with and without a disconnect
make live-demo
make failure-demo

# Stall the market stream for four seconds while the waiting area continues
.venv/bin/python -m storeflow.live --demo --stuck --duration 18 --down 4 --demo-fps 4

# One camera at the same input rate
.venv/bin/python -m storeflow.live --demo --single --duration 25 --demo-fps 4
```

Use separate runs. The process exits on completion, Ctrl+C or `make stop`. The local API reads atomic snapshots from `outputs/live.json`. Run the API in a second shell to watch the drill. Try **Monitor now** once the publishers have started. A fresh run has a fresh ID, begins with empty tracks and leaves previous SQLite journals intact.

To replace the bundled measurements with a fresh local benchmark, run these commands in order. Timing varies by machine and system load. The report script checks the recording hashes, processed frame counts, outage and recovery before generating the chart and tables.

```sh
.venv/bin/python -m storeflow.live --demo --single --duration 25 --demo-fps 4 --publish-sample
.venv/bin/python -m storeflow.live --demo --stuck --duration 18 --down 4 --demo-fps 4 --publish-sample
.venv/bin/python -m storeflow.live --demo --failure --duration 125 --demo-fps 4 --publish-sample
cp results/live.json results/live-4fps.json
.venv/bin/python -m storeflow.live --demo --failure --duration 125 --demo-fps 3 --publish-sample
.venv/bin/python scripts/rtsp_report.py
```

### What the simulator sends

- Two FFmpeg publishers send H.264 over RTSP/TCP to a MediaMTX listener on an ephemeral loopback port. Other server protocols and management endpoints are off. Run on a trusted machine. Local users can reach the listener.
- Each 960 × 540 recording plays once, forward. By default, each publisher sends 3 FPS. The single-camera, silent-stream and higher-load disconnect trials use `--demo-fps 4` for comparison. FFmpeg strips audio and metadata. It stretches short clips by `max(1, (requested seconds + 4) / recorded seconds)` to allow time for the publishers to start. Resampling may hold an image for several frames or skip intermediate images. See the [duration factors](../results/live.md) for each run. Use the original clips for crossing counts and wait-time evaluation.
- In the 125-second run, the fault thread stops the market publisher after 27 seconds, waits ten seconds and starts a fresh publisher at the next keyframe on the elapsed timeline. The stall variant suspends the original process, then closes its socket and replaces it to discard the backlog. No crossings or time above the queue threshold are inferred during the gap.
- The saved replay has `mode: recorded` and `source: loopback-recordings`. It stores one decoded image per available second near the fault. Each thumbnail has its own timestamp. Metrics cover the full session. The detector sees only pixels. The active monitor uses `mode: live` with `source: loopback-recordings` for the local drill or `source: camera` for configured cameras.

### Reading the numbers

| Field | Measurement |
|---|---|
| Publisher down | From sending the stop signal to observing the new publishing session in MediaMTX. Includes process startup. |
| Detection delay | Fault signal to observed disconnect or expiry of the stale deadline. |
| Observed gap | From signal-loss detection to the first accepted post-restart frame. Check the last valid sample for the earlier limit of what can be known. |
| Reconnection delay | From acceptance of the publisher to decoding the first usable image later processed successfully. |
| Other frames | Waiting area frames processed with receive times inside the publisher-down interval. |
| Inference | Resize and letterbox, ONNX Runtime, box decoding and NMS. |
| Processing | Start of detector through tracking and rule evaluation. |
| Decode to result | From a decoded BGR frame, including duplicate checking and the pending slot, through completed rules. Excludes transport, SQLite, JPEG, HTTP polling and display. Sensor-to-display latency was not measured. |
| Effective FPS | Processed frames divided by the whole monitoring interval including connection startup and interruption. Three blank warm-up calls precede timing. A decoded frame can be processed, discarded or pending at shutdown. Time with no frames is reported separately. |
| Peak memory and data | Approximately twice per second during monitoring. RSS summed over the monitor, publishers and broker may double-count shared pages. Data includes the two temporary stream files when present, latest JPEGs, JSON snapshot and SQLite data. Excludes installed dependencies, model, broker executable, cache, setup encoding and ephemeral journals. |

The execution host's UTC clock sets the start time. All offsets, duration thresholds and inferred UTC timestamps use the same monotonic clock. These runs used a shared Cloud CPU. Contention varies. The reader discards stale backlog and skips decoder flush packets. The slower rate trades temporal resolution for bounded latency. Fast turns or short passages may be lost. The separate stall check exercises a publisher that remains connected while silent.

## Authorized camera integration

1. Copy `configs/door.json` and `configs/queue.json` to an ignored `private/site/` directory. Keep the camera IDs. Calibrate each view, choose thresholds and leave `coverage` false and `initial` null unless all entrances are covered and an initial count is known. Shared detector settings `low` and `scale` must match.
2. Inject `STOREFLOW_DOOR_RTSP` and `STOREFLOW_QUEUE_RTSP` into the local process through a trusted secret store. Use authorized RTSP/TCP sources on a protected network. RTSP itself is unencrypted. The HTTP interface has no URL submission route. Do not pass camera URLs on a command line or embed them in configuration files.
3. Run `.venv/bin/python -m storeflow.live --config-dir private/site --duration 600`. Add `--single` to monitor only the entrance. Monitoring sessions are limited to one hour. After a gap, verify the headcount on site. If it is seven, for example, run `.venv/bin/python -m storeflow.live --reconcile door 7` in a second shell. Inspect the resulting `correction` event in the live trace. Only a covered, online camera accepts corrections. The request must reach a frame in the same epoch within three seconds. Raw directional totals remain intact. Reconciliation is disabled during benchmark publication.

Each camera has a decoder thread and one pending image, with newer images replacing older ones. A dedicated consumer runs tracking against the shared ONNX session. A blocked camera cannot hold the other camera's inference slot. Read and connect timeouts are one and two seconds. Backoff grows from 250 ms to 1.5 s. With no fresh image for 800 ms, the view is stale. Dropped frames never enter the tracker. A new connection or a lapse of over two seconds between processed samples also breaks track continuity. No queue time accrues across a declared gap.

The reader rejects missing or non-increasing media timestamps within a connection. After reconnecting it also rejects byte-identical images from a 256-frame rolling history of digests. Exact static views can therefore remain unknown until they change. A camera that retranscodes old content under new timestamps, or replays older footage outside this window, needs trustworthy source sequence numbers. Validate that behavior with the recorder vendor before using this for site totals.

Each camera writes `outputs/live-<run>-<camera>.sqlite`. The metadata table records start, configuration and model hash. The samples table commits state, counts, tracks, UTC and events in one row per monotonic time. It contains no pixels or source URI. The live API exposes at most 130 seconds of recent history, 4,800 frame records and 2,048 events per camera. A latest JPEG is stored separately for monitoring. Access is local and unauthenticated. Restrict filesystem access, avoid shared workstations, agree on retention and remove private outputs after review.

### Local inspection

`GET /api/v1/cameras` exposes health. `GET /api/v1/live.json` returns the latest trace. `GET /api/v1/live/door.jpg` and `GET /api/v1/live/queue.jpg` expose the most recent available current frame. Check the run mode and update time before treating any snapshot as current, especially after process failure. With the API stopped, inspect a saved journal directly.

```sql
SELECT t, json_extract(frame, '$.state') AS state, events
FROM samples
WHERE events <> '[]'
ORDER BY t;
```
