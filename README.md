# StoreFlow · People counting and queue analytics

**Did a shopper leave, or did a cart hide their feet?** Check the video behind a count, see when a checkout got busy and find the intervals a camera missed.

[**Watch the 59-second demo**](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/3153e38428e95df1d80ec4ce12e0f13bae915e11/StoreFlow.mp4) · [**See the 59-second retail test**](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/3153e38428e95df1d80ec4ce12e0f13bae915e11/Supermarket.mp4) · [Download the local replay](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/3153e38428e95df1d80ec4ce12e0f13bae915e11/StoreFlow-replay.zip) · [Read a sample report](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/3153e38428e95df1d80ec4ce12e0f13bae915e11/door-report.pdf)

[![Cart-obstructed supermarket entrance. The event log separates two counts from eleven proposed crossings held for review.](docs/images/entrance.png)](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/3153e38428e95df1d80ec4ce12e0f13bae915e11/StoreFlow.mp4)

## Recovering missed crossings

**Lane assist matched all six passages on the masked 100-second grocery clip that Guard missed. Neither rule produced an extra count there.** All six new counts are estimates from motion above the floor line. Two just met the one-second matching limit. The improvement did not carry over to the original frames before masking or to the following minute. This is an optional recording feature in [v1.3.0 prerelease](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases/tag/v1.3.0).

| Elevated camera | Guard · matches / labels, extra | With lane assist |
|---|---|---|
| Busy grocery aisle, masked, development | 0/6, 0 extra | **6/6, 0 extra** |
| Same 100 s before privacy masking | 5/6, 2 extra | 5/6, 2 extra |
| Following 60 s before privacy masking | 2/4, 3 extra | 2/4, 3 extra |
| Quieter grocery aisle, masked, 120 s | 2/2, 0 extra | 2/2, 0 extra |
| Two housewares lanes in one 65 s clip | 3/6, 3 extra | 3/6, 3 extra |
| Accelerated overhead grocery aisle, 9.8 s | 0/7, 0 extra | 0/7, 0 extra |
| Archival supermarket threshold with carts, 10 s | No complete passage visible, 0 extra | No complete passage visible, 0 extra |

The archival shot tests false counts at a door. Both pedestrians on a separate sidewalk line went undetected as crossings. We still need a long, normal-speed elevated entrance recording with verified shoppers pushing carts across the threshold. The two accelerated shots include two such cart users in an **internal aisle**.

[How to set up lane assist](docs/lane.md) · [Results, failure cases and timing](results/lane/README.md) · [Doorway shot](fixtures/forecourt.mp4) · [Source credits](docs/recordings.md)

## What the tracker counts

Guard checks both sides of a line before accepting a count. At the McChord entrance it held four apparent exits while carts blocked the floor. It also cost one previously matched entry. Here are the rerun results with lane assist disabled.

| Recording | Crowd · v1.1 | Guard · v1.2 |
|---|---|---|
| Four original supermarket doors, 9 passages | 7 matched, 2 missed, 10 extra | **6 matched, 3 missed, 0 extra** |
| Crowded group, 9 passages | 8 matched, 1 missed, 3 extra | **8 matched, 1 missed, 1 extra** |
| Ljubljana supermarket gate, 62 s, 8 passages | 4 matched, 4 missed, 4 extra | 3 matched, 5 missed, 3 extra |
| Elevated grocery CCTV, quieter aisle, 120 s, 2 passages | 2 matched, 0 missed, 0 extra | 2 matched, 0 missed, 0 extra |
| Elevated grocery CCTV, busier aisle, 100 s, 6 passages | 1 matched, 5 missed, 0 extra | 0 matched, 6 missed, 0 extra |
| Elevated homecare store, 111 s, 10 mat crossings | 6 matched, 4 missed, 15 extra | 5 matched, 5 missed, 5 extra |
| Elevated housewares aisle, 65 s, 6 passages | 4 matched, 2 missed, 7 extra | 3 matched, 3 missed, 3 extra |
| Three supermarket checkout zones, 18 samples | 1.33 people mean absolute error | 1.33 people mean absolute error |

A match requires the correct direction and confirmation within one second of an AI-assisted visual label. Each row describes a separate test. At the four original doors, F1 rose from 0.538 to 0.800. **The longer supermarket gate got worse on F1** (0.500 to 0.429). Checking each time against the video explains how a late confirmation can create a miss and an extra. Guard is optional and limited to recordings. Use an independent tally before trusting a new view.

In the homecare store, the in/out totals happened to agree while only five of ten events matched. The checkout area there had a mean absolute error of 4.57 people across 111 samples and missed both alerts.

The elevated grocery CCTV shows hand baskets in two aisles in a commercial shopping complex. The exact store format is unverified. The 62-second supermarket entrance with wheeled carts was filmed near customer height. No single long recording here validates a cart-obstructed supermarket door from above. Only aggregate measurements are published for evaluation-only CCTV.

[Full results](results/guard/README.md) · [Review decisions and timing](docs/guard.md) · [CCTV checks](docs/cctv.md) · [Source credits](docs/recordings.md) · [Earlier supermarket clips](docs/supermarkets.md) · [Market and waiting experiment](docs/footage.md)

Independent project using real, masked recordings. No client deployment. The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.

## Try the recorded evidence

Run `make demo` in a clone or the extracted replay and open [127.0.0.1:9000](http://127.0.0.1:9000/). With Python alone use `python3 scripts/serve.py demo`. Playback works locally without a model, account, GPU or camera. Stop with Ctrl+C.

1. Select **Store entrance**, then **11 held for review**. At 3.6 seconds the bottom of a tracked box jumps over the line. No exit is counted.
2. Switch to **Supermarket gate**. At 41.83 seconds compare the confirmation with the estimated line crossing. Select **Checkout line** for a separate view of an existing queue at startup.
3. In **Market passage**, scrub past 20 seconds. Two visitors move against the arrow. The counter measures passages, including repeat movement.
4. In **Waiting area**, select the alert. Five or more people must remain inside for two seconds. The zone estimates presence. This is a separate outdoor waiting experiment.
5. In **Track review**, pause at 3.9 s. The same YOLOX-Tiny detections feed both trackers. Reducing the association threshold from 0.45 to 0.30 keeps the second passage. See [what still fails](docs/evaluation.md).
6. In **Stream health**, select the gap, then the first frame back. Forward-only RTSP playback tests a real disconnect on loopback. The gap stays visible. Occupancy is unknown under partial camera coverage.

## Analyze a recording

Use the full repository, Python 3.12 and [setup instructions](docs/setup.md). Review [the model and rights notes](NOTICES.md) before downloading weights.

```sh
make setup
make model
make analyze INPUT=web/sample/door.mp4 CONFIG=configs/door.json
make crowd-model
make guard INPUT=web/sample/carts.mp4 CONFIG=configs/carts.json
make analyze INPUT=fixtures/forecourt.mp4 CONFIG=configs/forecourt.json
make api
```

Run `make evaluate-lane` for the paired Guard comparison on 15 public recordings and the extra gates, including a sixteenth recording at an elevated supermarket entrance. [Reuse the measured detections](docs/lane.md#reproduce) to skip model inference. Run `make evaluate-crowd` to reproduce five profiles across 13 clips, or `make evaluate` for the original single-setting test. The optional crowd model is a separate 101 MB download. On the 200-frame group clip an AMD EPYC 9V45 runner achieved 3.07 FPS for decode and detection with Crowd versus 29.44 FPS with Tiny. These timings exclude tracking, exports and display.

The local app adds **Analyze** for authorized MP4s. Draw the line and queue zone on your camera view, flip the entry direction and save the settings. Review the annotated MP4, event CSV, per-frame counts, JSON summary and HTML report in `outputs/<run>/`. Replaying never changes stored counts.

For a pilot, start with a fixed view, a visible floor and an agreed manual count. Review an opening rush, quiet periods, U-turns and difficult lighting. A blind entrance, moving camera or prolonged overlap can break the estimate.

| Explore | References |
|---|---|
| Reproduce the measurements | [Guard comparison](results/guard/README.md) · [Crowd comparison](results/crowd/README.md) · [Original comparison](results/README.md) · [Protocol and failure analysis](docs/evaluation.md) · [Footage and labels](docs/footage.md) |
| Connect an application | [Architecture and API](docs/integration.md) · [Camera settings](docs/setup.md) · [RTSP guide](docs/live.md) · [Original performance](results/live.md) · [RTSP retest](docs/guard.md#live-reliability-retest) |
| Inspect the UI | [Supermarket gate](docs/images/carts.png) · [Store entrance](docs/images/entrance.png) · [Waiting area](docs/images/waiting-area.png) · [Comparison](docs/images/comparison.png) · [Outage](docs/images/recovery.png) · [Phone](docs/images/mobile.png) |
| Review distribution terms | [Notices and model checksum](NOTICES.md) · [Release downloads](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases) |

Original work rights reserved. Review model rights before commercial use. No face recognition, demographics or cross-camera identity matching.
