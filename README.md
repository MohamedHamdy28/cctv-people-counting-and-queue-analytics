# StoreFlow · People counting and queue analytics

**How busy was the entrance, when did the line grow, and what did the camera miss?** Select a count or alert to see its timestamp, the people in view and the reason it was recorded.

[**Watch the 59-second demo**](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/ca62535dfed572fe2e9855ea6fc61f51b04e908c/StoreFlow.mp4) · [Download the replay](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/ca62535dfed572fe2e9855ea6fc61f51b04e908c/StoreFlow-replay.zip) · [Open the two-page report](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/ca62535dfed572fe2e9855ea6fc61f51b04e908c/door-report.pdf) · [See the tracking fix](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/ca62535dfed572fe2e9855ea6fc61f51b04e908c/Comparison.mp4)

[![Checkout line showing the marked section, estimates and a visual count check](docs/images/checkout.png)](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/ca62535dfed572fe2e9855ea6fc61f51b04e908c/Supermarket.mp4)

[**Watch the supermarket test · 25 seconds**](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/ca62535dfed572fe2e9855ea6fc61f51b04e908c/Supermarket.mp4) · [View the benchmark](results/crowd/README.md) · [Inspect errors](docs/crowd.md)

**What changed in v1.1?** A higher-resolution person detector and motion tracking matched ten more passages on the original difficult clips. A real supermarket doorway also showed why an operator needs to inspect the video behind each count.

| Measurement | Original | Crowd profile |
|---|---:|---:|
| Crossings on three repeat clips · 20 labeled events | 6 matched, 14 missed, 1 extra | **16 matched**, 4 missed, 3 extra |
| F1 on those clips | 0.444 | **0.821** |
| Supermarket doorways · 4 views, 9 labeled events | 8 matched, 10 extra | 7 matched, 10 extra |
| Supermarket checkout zones · 3 views, 18 samples | 1.67 people mean absolute error | **1.33 people** mean absolute error |

These are directional matches within one second of AI-assisted visual labels. The original clips are a regression check. The seven supermarket shots span 50 seconds, including two archival views. All ten extra doorway events came from a cart-obstructed entrance at McChord. Keep a human check on that view. Crowd is optional and runs offline. The standard profile remains available for live feeds.

The footage comes from [public-domain supermarket recordings](docs/supermarkets.md), [Elekes Andor’s Budapest market and a filmed waiting experiment by Kónya, Boomers and Sieben](docs/footage.md). The recordings are masked and muted. This independent project has no client deployment.

The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.

## Try the recorded evidence

Run `make demo` in a clone or the extracted replay and open [127.0.0.1:9000](http://127.0.0.1:9000/). With Python alone use `python3 scripts/serve.py demo`. Playback works locally without a model, account, GPU or camera. Stop with Ctrl+C.

1. Open **Store entrance** and select **Against arrow** at 3.6 seconds. A cart obscures the floor. Check the next two direction changes on the same track.
2. In **Checkout line**, scrub from the first frame to 2 seconds. Five people were visually marked in the front section. A four-second shot cannot establish customer wait time.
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
make crowd INPUT=web/sample/checkout.mp4 CONFIG=configs/checkout.json
make api
```

Run `make evaluate-crowd` to reproduce five profiles across 13 clips, or `make evaluate` for the original single-setting test. The optional crowd model is a separate 101 MB download. On the 200-frame group clip an AMD EPYC 9V45 runner achieved 3.07 FPS for decode and detection with Crowd versus 29.44 FPS with Tiny. These timings exclude tracking, exports and display.

The local app adds **Analyze** for authorized MP4s. Draw the line and queue zone on your camera view, flip the entry direction and save the settings. Review the annotated MP4, event CSV, per-frame counts, JSON summary and HTML report in `outputs/<run>/`. Replaying never changes stored counts.

For a pilot, start with a fixed view, a visible floor and an agreed manual count. Review an opening rush, quiet periods, U-turns and difficult lighting. A blind entrance, moving camera or prolonged overlap can break the estimate.

| Explore | References |
|---|---|
| Reproduce the measurements | [Crowd comparison](results/crowd/README.md) · [Original comparison](results/README.md) · [Protocol and failure analysis](docs/evaluation.md) · [Footage and labels](docs/footage.md) |
| Connect an application | [Architecture and API](docs/integration.md) · [Camera settings](docs/setup.md) · [RTSP guide](docs/live.md) · [Original performance](results/live.md) · [RTSP retest](docs/crowd.md#stream-retest) |
| Inspect the UI | [Store entrance](docs/images/entrance.png) · [Waiting area](docs/images/waiting-area.png) · [Comparison](docs/images/comparison.png) · [Outage](docs/images/recovery.png) · [Phone](docs/images/mobile.png) |
| Review distribution terms | [Notices and model checksum](NOTICES.md) · [Release downloads](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases) |

Original work rights reserved. Review model rights before commercial use. No face recognition, demographics or cross-camera identity matching.
