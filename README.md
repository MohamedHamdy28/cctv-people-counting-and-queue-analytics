# StoreFlow · People counting and queue analytics

**How many people walked in, when did checkout get busy, and what happened when a camera went offline?** Review each count against the frame that triggered it.

[**Watch the captioned 59-second demo**](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/dc309ed07dd3e8fe8d977c8a601059adeb6af85b/StoreFlow.mp4) · [Download the replay](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/dc309ed07dd3e8fe8d977c8a601059adeb6af85b/StoreFlow-replay.zip) · [Open a two-page report](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/dc309ed07dd3e8fe8d977c8a601059adeb6af85b/door-report.pdf)

[![StoreFlow entrance replay with directional counts, temporary tracks and event history](docs/images/dashboard.png)](https://raw.githubusercontent.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/dc309ed07dd3e8fe8d977c8a601059adeb6af85b/StoreFlow.mp4)

All examples use **original synthetic footage**. YOLOX-Tiny detected people from the pixels on CPU. These are controlled demonstrations, with no field deployment or real-camera accuracy claim.

| Question | Measured result |
|---|---|
| Can I check the door count? | **25 of 26** passages matched direction and time across three held-out clips. One entry was missed in a crowd. |
| When did checkout peak? | **5 people at 10.3 s**, one alert. Mean absolute zone error was **0.12 people** over 200 frames of one checkout clip. |
| Did the other camera keep working? | **41 checkout frames** processed during a 10.41 s entrance interruption. A fresh frame arrived 1.02 s after restart in a 125 s local RTSP test. |

## Try the recorded evidence

From a clone or the extracted replay package, run `make demo` and open [127.0.0.1:9000](http://127.0.0.1:9000/). Only Python 3 and Make are needed. With just Python, run `python3 scripts/serve.py demo`. Stop with Ctrl+C. No camera, account, model, GPU or external requests.

1. Select **Main entrance** and the **6.8 s** event. Watch one person leave while another enters. Net flow alone hides both movements.
2. At **Checkout**, select the alert. Three people must stay in the marked zone for two seconds. A count of people in a polygon cannot establish their waiting times.
3. Select **Track review**. With identical detections, lowering the minimum box overlap from 0.30 to 0.18 recovered the two missed passages on this clip. Both settings scored 25/26 on held-out scenes.
4. In **Stream health**, jump to the gap and then to the first frame back. Confirmed totals survive. Occupancy remains unknown until reconciliation.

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
| Inspect the UI | [Checkout](docs/images/checkout.png) · [Comparison](docs/images/comparison.png) · [Outage](docs/images/recovery.png) · [Phone](docs/images/mobile.png) |
| Review distribution terms | [Notices and model checksum](NOTICES.md) · [Release downloads](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases) |

Original work rights reserved. Pretrained weights are separate. No face recognition, demographics or cross-camera identity matching.
