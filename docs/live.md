# What happens when a camera goes offline?

Open **Stream health** in the bundled replay to inspect a measured interruption. Select the gap to check that the entrance has no frame. The other camera still has observations. A restored connection starts a fresh tracking epoch. The counter keeps confirmed entries and exits, but its occupancy estimate stays unknown. Someone may have crossed while the camera was down.

[Measured throughput and interruption timeline](../results/live.md) · [Per-frame trace](../web/sample/live.json) · [Stalled source test](../results/live-stuck.json)

## Reproduce the drill

After setup and model verification, use a local shell at the project root. The simulator supports Linux and macOS on x86-64 or ARM64. It requires FFmpeg and ffprobe on PATH, with the libx264 encoder available. First use fetches [MediaMTX v1.15.6](https://github.com/bluenviron/mediamtx/releases/tag/v1.15.6), approximately 25 MB. StoreFlow verifies the archive SHA-256 against a pinned digest before extracting its binary and [MIT license](https://github.com/bluenviron/mediamtx/blob/v1.15.6/LICENSE) into a temporary directory. Neither binary nor archive is bundled here.

```sh
# Two local publishers, with and without a disconnect
make live-demo
make failure-demo

# Stall the entrance socket for four seconds while the checkout continues
.venv/bin/python -m storeflow.live --demo --stuck --duration 18 --down 4

# One camera at the same input rate
.venv/bin/python -m storeflow.live --demo --single --duration 25
```

Use separate runs. The process exits on completion, Ctrl+C or `make stop`. The local API reads atomic snapshots from `outputs/live.json`. Run the API in a second shell to watch the drill. Try **Monitor now** once the publishers have started. A fresh run has a fresh ID, begins with empty tracks and leaves previous SQLite journals intact.

To replace the bundled **synthetic** evidence with a fresh local benchmark, run these commands in order. Timing varies by machine and system load. The report script verifies the measured trace before generating the chart and tables.

```sh
.venv/bin/python -m storeflow.live --demo --single --duration 25 --publish-sample
.venv/bin/python -m storeflow.live --demo --stuck --duration 18 --down 4 --publish-sample
.venv/bin/python -m storeflow.live --demo --failure --duration 125 --publish-sample
.venv/bin/python scripts/rtsp_report.py
```

### What the simulator sends

- Two FFmpeg publishers send H.264 over RTSP/TCP to a MediaMTX listener on an ephemeral loopback port. Other server protocols and management endpoints are off. Run on a trusted machine. Local users can reach the listener.
- Each 960 × 540 synthetic clip makes a continuous round trip, forward then backward, played at 4 FPS. For the 125-second run each passage takes 3.225 times its original duration. No repeated seek-to-zero loop is used. The longer, retimed motion is a transport workload. The tracking benchmark uses original media timing.
- The fault thread stops the entrance publisher after 27 seconds, waits ten seconds and starts a new publisher at the next keyframe of the elapsed timeline. The stall variant suspends the original process, then closes its socket and replaces it to discard the backlog. No events are inserted for the missing media.
- The recorded view stores one actual decoded image per available second near the fault. Each thumbnail has its own capture timestamp. Metrics cover the full session. The reader never gets renderer positions or reference labels.

### Reading the numbers

| Field | Measurement |
|---|---|
| Publisher down | From sending the stop signal to observing the new publishing session in MediaMTX. Includes process startup. |
| Detection delay | Fault signal to observed disconnect or expiry of the stale deadline. |
| Observed gap | From signal-loss detection to the first accepted post-restart frame. Check the last valid sample for the earlier limit of what can be known. |
| Reconnection delay | From acceptance of the publisher to decoding the first usable image later processed successfully. |
| Other frames | Checkout frames processed with receive times inside the publisher-down interval. |
| Inference | Resize and letterbox, ONNX Runtime, box decoding and NMS. |
| Processing | Start of detector through tracking and rule evaluation. |
| Decode to result | From a decoded BGR frame, including duplicate checking and the pending slot, through completed rules. Excludes transport, SQLite, JPEG, HTTP polling and display. Sensor-to-display latency was not measured. |
| Effective FPS | Processed frames divided by the whole monitoring interval including connection startup and interruption. Three blank warm-up calls precede timing. A decoded frame can be processed, discarded or pending at shutdown. Time with no frames is reported separately. |
| Peak memory and data | Approximately twice per second during monitoring. RSS summed over the monitor, publishers and broker may double-count shared pages. Data includes the two temporary stream files when present, latest JPEGs, JSON snapshot and SQLite data. Excludes installed dependencies, model, broker executable, cache, setup encoding and ephemeral journals. |

The execution host's UTC clock sets the start time. All offsets, duration thresholds and inferred UTC timestamps use the same monotonic clock. These runs used a shared Cloud CPU. Contention varies. A preliminary 10 FPS stress run alongside heavy rendering dropped frames and exposed delayed frames at decoder shutdown. The simulator now uses 4 FPS per source, discards stale backlog and skips decoder flush packets. The slower rate trades temporal resolution for bounded latency. Fast turns or short passages may be lost. The separate stall check exercises a publisher that remains connected while silent.

## Authorized camera integration

1. Copy `configs/door.json` and `configs/queue.json` to an ignored `private/site/` directory. Keep their IDs. Set `synthetic` to false. Calibrate each view, choose thresholds and set `coverage` to false and `initial` to null unless all entrances are covered and an initial count is known. Shared detector settings `low` and `scale` must match.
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
