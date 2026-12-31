# Local integration

```mermaid
flowchart LR
  A[Authorized recording] --> B[PyAV ordered decode]
  C[Authorized RTSP] --> D[One pending frame per camera]
  B --> E[YOLOX-Tiny on CPU]
  B --> P[Optional YOLOX-M for recordings]
  P --> F
  D --> E
  E --> F[Camera-local tracker]
  F --> G[Line and zone rules]
  G --> H[(SQLite journals)]
  G --> I[MP4, JSON, CSV and report]
  G --> J[Live status and latest frame]
  I --> K[Local API]
  J --> K
  K --> L[Operator dashboard]
  M[Bundled read-only replay] --> L
  N[Independent annotations] --> O[Paired evaluation]
  I --> O
```

The recording worker handles one job at a time. Media PTS drives tracking. RTSP workers use monotonic intervals and UTC event times. A process restart creates a fresh live run. Ordinary reconnects within a run preserve confirmed totals, mark occupancy unknown and reset tracking. The local recording journal commits metadata, events and counts together. Unique keys are run plus event sequence, or run plus presentation time. Re-saving a run replaces its evidence in a transaction. A reopened dashboard reads completed artifacts from disk. Interrupted uploads get an error at server restart and can be resubmitted as a new run. Jobs do not resume in the middle of a file.

The five bundled recording IDs are `door`, `queue`, `entrance`, `checkout` and `carts`. Use the last three for the new supermarket replays. In recording uploads the optional booleans `detail` and `crowd` select the detector path and association method independently. Enable both for Crowd. Add `steady` for sustained crossings. Omitted flags default to false. See [profile definitions](crowd.md).

## HTTP contract

Run `make api` on the trusted operator machine. Try `.venv/bin/python scripts/client.py door` or use a real run ID. The default base URL is `http://127.0.0.1:9000/api/v1`. Use the root `/openapi.json` for request schemas. Responses are JSON unless noted. Errors return a status and detail. A submitted run can also end in status error. Never send credentials or remote addresses to the API.

| Method and route | Result |
|---|---|
| GET /health | Process health. Does not promise model availability. |
| GET /cameras | Latest camera states or recorded mode. |
| POST /config | Validate and normalize a camera configuration. |
| POST /runs | Multipart file and config JSON string. 202 returns an id, 409 indicates a busy worker. Only local MP4 bytes are accepted. |
| GET /runs/{id} | Current status, progress percent and any error. |
| GET /runs/{id}/events | Clip time t in seconds, kind, temporary track or null, detail and epoch. |
| GET /runs/{id}/metrics | Ordered counts, alert, threshold duration in seconds, state and epoch per frame. |
| GET /runs/{id}/replay | The series plus normalized track boxes, camera configuration, video reference and summary. |
| GET /runs/{id}/files/{file} | Local analysis files include video.mp4, annotated.mp4, events.csv, counts.csv, summary.json and report.html. Use door or queue for bundled examples except annotated MP4, which is in the release. |
| GET /comparison | Paired market test with expected and measured counts and the configuration change. |
| GET /live.json | Recent history and camera health from a locally launched monitor. |
| GET /live/{camera}.jpg | Latest available online snapshot for door or queue. |

```sh
curl --fail -F file=@web/sample/door.mp4 -F 'config=<configs/door.json' http://127.0.0.1:9000/api/v1/runs
python3 scripts/client.py RUN_ID
```

A recording event is shaped like `{"t":3.4,"kind":"entry","track":16,"detail":"Confirmed line transition","epoch":0}`. Use the run ID and event position for polling deduplication. Entry and exit can occur at the same timestamp. Gap and recovery events delimit missing video. Corrections set a new observed headcount without editing directional totals. Never convert unknowns to zero.

## Boundaries for deployment

- All recording outputs, raw uploads in progress, live journals and transient snapshots stay on this computer in ignored outputs/. Completed jobs delete the temporary upload and keep a silent analysis copy, event evidence and exports. SQLite contains metadata and observations without pixel data. Temporary IDs expire. No face analysis or cross-camera matching. Choose short retention and delete run folders and relevant database rows according to site policy.
- Bind to loopback. There is no user authentication, tenant isolation or remote control surface for camera URLs. Use only recordings you are entitled to process, restrict workstation access and comply with local notice, consent and data protection requirements. Treat all generated reports and videos as sensitive.
- Replace the detector with a callable from BGR image to normalized left, top, right, bottom and score tuples. Engine also accepts a tracker with active tracks and an update method yielding current and expired tracks. For a busier site, first measure decode cost, per-camera p95 latency, stale time and drop rate at realistic motion and lighting. Compare count errors on held-out site annotations after every change in resolution or sampling.
- A future NVIDIA deployment could use the ONNX Runtime CUDA or TensorRT provider after validating operator support, memory, power and numeric drift. Test hardware decode and batching against the maximum acceptable delay. No GPU or Jetson result is claimed. A site rollout also needs monitoring, protected storage, network controls, maintenance and a documented manual reconciliation procedure.

## Recorded crossing review

Set `guard: true` in a recorded configuration to inspect up to 0.5 seconds of future track observations. The CLI shortcut `make guard` also enables `detail` and `crowd`. For the same settings in Analyze select both Crowd and Guard. Guard cannot run with Steady, in streaming mode or in the controlled IoU-only comparison.

A held crossing remains in the event list as `kind=review`, with a `proposed` direction and text reason. Track loss and occupancy warnings have no proposed direction. Only `entry` and `exit` contribute to the confirmed counters. The summary field `held` is a subset of `reviews`. A held crossing invalidates any prior occupancy estimate. In Guard output the optional `line_time` estimates when the observed anchor traversed the segment. The event timestamp `t` remains the confirmation time. CSV detail includes both times for a confirmed passage when available. The per-frame queue and alert stream stay independent of this decision.
