# StoreFlow · People counting and queue analytics

**How busy was the entrance, when did the line grow, and what did the camera miss?** Select a count or alert to see its timestamp, the people in view and the reason it was recorded.

[**Watch the 59-second demo**](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/89715c1a77397d7f040a7c2f4ade981b170296ff/StoreFlow.mp4) · [Download the replay](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/89715c1a77397d7f040a7c2f4ade981b170296ff/StoreFlow-replay.zip) · [Open the two-page report](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/89715c1a77397d7f040a7c2f4ade981b170296ff/door-report.pdf) · [See the tracking fix](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/89715c1a77397d7f040a7c2f4ade981b170296ff/Comparison.mp4)

[![Recorded market passage with directional counts, temporary tracks and event history](docs/images/dashboard.png)](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/89715c1a77397d7f040a7c2f4ade981b170296ff/StoreFlow.mp4)

**Real footage, processed locally.** Elekes Andor filmed the Budapest market passage. Kónya, Boomers and Sieben filmed the outdoor waiting experiment in Bochum. These are separate recordings, cropped, muted and masked under [CC BY 4.0](docs/footage.md). This independent project has no customer deployment. All reference counts are AI-assisted visual estimates.

| Operator question | Measured result |
|---|---|
| Can I trust the count? | A tracker change recovered two passages on the market development clip, from **6/8 to 8/8**. On three harder held-out excerpts it matched **6/20**, missed 14 and added one false crossing. Check each view before relying on totals. |
| When did the waiting area fill up? | One alert at **20.9 s**. The estimate peaked at nine people, one below the visual peak. Average absolute error was **0.32 people** over 28 one-second observations. |
| Did the second feed continue? | **32 frames** processed during a 10.58 s publisher interruption. The market feed delivered a usable frame **1.18 s** after restart on a 125-second local RTSP test at 3 FPS per source. |

## Try the recorded evidence

Run `make demo` in a clone or the extracted replay and open [127.0.0.1:9000](http://127.0.0.1:9000/). With Python alone use `python3 scripts/serve.py demo`. Playback works locally without a model, account, GPU or camera. Stop with Ctrl+C.

1. In **Market passage**, scrub past 20 seconds. Two visitors move against the arrow. The counter measures passages, including repeat movement.
2. In **Waiting area**, select the alert. Five or more people must remain inside for two seconds. The zone estimates presence. Customer wait times and checkout accuracy are unverified.
3. In **Track review**, pause at 3.9 s. The same YOLOX-Tiny detections feed both trackers. Reducing the association threshold from 0.45 to 0.30 keeps the second passage. See [what still fails](docs/evaluation.md).
4. In **Stream health**, select the gap, then the first frame back. Forward-only RTSP playback tests a real disconnect on loopback. The gap stays visible. Occupancy is unknown under partial camera coverage.

## Analyze a recording

Use the full repository, Python 3.12 and [setup instructions](docs/setup.md). Review [the model and rights notes](NOTICES.md) before downloading weights.

```sh
make setup
make model
make analyze INPUT=web/sample/door.mp4 CONFIG=configs/door.json
make api
```

The local app adds **Analyze** for authorized MP4s. Draw the line and queue zone on your camera view, flip the entry direction and save the settings. Review the annotated MP4, event CSV, per-frame counts, JSON summary and HTML report in `outputs/<run>/`. Replaying never changes stored counts.

For a pilot, start with a fixed view, a visible floor and an agreed manual count. Review an opening rush, quiet periods, U-turns and difficult lighting. A blind entrance, moving camera or prolonged overlap can break the estimate.

| Explore | References |
|---|---|
| Reproduce the measurements | [Results](results/README.md) · [Protocol and failure analysis](docs/evaluation.md) · [Footage and labels](docs/footage.md) |
| Connect an application | [Architecture and API](docs/integration.md) · [Camera settings](docs/setup.md) · [RTSP guide](docs/live.md) · [Performance](results/live.md) |
| Inspect the UI | [Waiting area](docs/images/waiting-area.png) · [Comparison](docs/images/comparison.png) · [Outage](docs/images/recovery.png) · [Phone](docs/images/mobile.png) |
| Review distribution terms | [Notices and model checksum](NOTICES.md) · [Release downloads](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases) |

Original work rights reserved. Review model rights before commercial use. No face recognition, demographics or cross-camera identity matching.
