# What improved on crowded recordings?

This is the v1.1 benchmark. The current Store entrance replay keeps the old proposals and marks uncertain crossings for review. See [the v1.2 comparison](guard.md).

[All measurements and errors](../results/crowd/README.md) · [Exact profile switches](../results/crowd/profiles.json) · [Supermarket sources](supermarkets.md) · [Original association test](evaluation.md)

On the same 750 masked frames the original system matched **6 of 20** directional crossings. The Crowd profile matched **16 of 20**. It missed four and produced three extra predictions. The biggest gain came from the detector path. The group dispersal clip also shows why better crossing recall need not mean better zone counts.

![Five measured profiles with extras](../results/crowd/crowd.svg)

| Repeat clip | Original matches | Tracker only | Detector path only | Crowd | Crowd extras |
|---|---:|---:|---:|---:|---:|
| Partly hidden market aisle | 0/4 | 1/4 | 3/4 | 4/4 | 0 |
| Simulated low light on real video | 2/7 | 4/7 | 3/7 | 4/7 | 0 |
| Group leaving together | 4/9 | 4/9 | 9/9 | 8/9 | 3 |

**Failure to inspect.** In the [group replay data](../results/crowd/stress-crowd.json), the first passage at 6.3 s is missing. Track 41 generates a false reverse event at 8.4 s. Two additional predictions at 9.6 and 14.6 s match already-used references. The estimated peak is eight people against five sampled. The detector path with the original tracker did better on this particular clip, matching nine and making two extra predictions. In the dim view the missed passages are at 9.1, 13.6 and 23.2 s. No infrared test was performed.

## Why the supermarket view matters

![Four-second checkout line with independent reference check](images/checkout.png)

Seven supermarket shots total 50 seconds. The four door views have nine labeled events and the three checkout views have 18 whole-second zone readings. These descriptive totals include the final two clips. See the [separate partitions](../results/crowd/README.md) to avoid counting a recording twice.

| Supermarket question | Original | Crowd | What changed |
|---|---:|---:|---|
| Doorway matches | 8/9 | 7/9 | Both issued ten extra predictions, all at McChord. F1 fell from 0.593 to 0.538. |
| Checkout mean absolute error | 1.67 people | 1.33 people | Total absolute error fell from 30 to 24 over 18 snapshots. One alert was false and one missed with Crowd. |
| Other aisle movement | 2/2 | 2/2 | Two opposite passages across the aisle in the archival checkout shot. Excluded from the doorway total. |

Crowd recovered the one Camp Humphreys exit missed by Legacy but lost a McChord entry and one archival exit. The crowd profile is unsuitable as a general supermarket default. On the dim archival lanes, zone MAE was unchanged at 0.83 over 12 observations. At Camp Pendleton both profiles estimated zero then one person against four in each sample. The shot lasts just two seconds.

At Kirtland, five people were visually marked in the front section of a longer line. The Crowd readings were **0, 6, 5 and 4** at seconds 0–3. Zero is the real cold start, retained in every metric. The estimate peaks at six at 0.9 s. The zone alert appears at 2.4 s. These frames show an existing line. They cannot measure service rate or how long a person waited.

At McChord, carts and cropped legs repeatedly move the detected bottom edges across the line. In **Store entrance**, inspect temporary track 15 at 3.6, 4.6 and 4.8 s. The exit, entry and exit sequence is inconsistent with the visual labels. The profile matches three of four labeled entries but adds ten crossings. Two reference times are themselves approximate. Do not rely on this viewpoint for unattended counts. A useful next test is a fixed overhead view of the approach and exit beyond the carts, with an independent operator tally.

![McChord evidence with the count check](images/entrance.png)

The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.

## What each switch does

- **Legacy** uses the shipped v1.0 settings, including the 0.30 association threshold. The earlier isolated 0.45 → 0.30 demonstration stays separate.
- **Tracker** keeps YOLOX-Tiny and changes association and anchor handling. It predicts short-term motion and considers overlap, displacement relative to box size, change in scale and elapsed missed frames. Assignment may leave a track unmatched. Established tracks get priority. Weak candidates can keep a tentative trajectory for up to two missed frames. They become eligible after a high-confidence hit or three observations with a peak score of at least 65% of the high threshold. A seed can establish the starting side but cannot emit by itself. The zone check places a clipped bottom or right anchor just inside the final image pixel. No crossing is emitted on extrapolated motion alone.
- **Detail** keeps the original tracker and replaces the detector path. YOLOX-M at 640 × 640 uses conditional brightness gain up to 3.5× when the sampled 85th percentile of luma is below 145. Non-maximum suppression changes from 0.50 to 0.60 to preserve more overlapping boxes. The 416 scale in the base configuration applies to Tiny only. Detail is a package of changes, so this comparison cannot isolate model size.
- **Crowd** combines Detail and Tracker. Within each detector pair the exact same detections are reused. Across detector paths the same decoded frames, geometry, sampling schedule, deadband and scoring protocol apply.
- **Steady** adds a separate persistence check. The measured anchor must remain on each side for at least 0.2 s over at least three observed frames. The deadband is the larger of the configured value and 4% of the box span projected on the line normal. A gap over 0.4 s resets the evidence streak. The event is timestamped at confirmation. This can delay fast passages beyond tolerance. It cut McChord extras to four but retained only one valid crossing. On the original 20 it matched 12 with three extras. It is optional.

The lighter profile remains the default for compatibility, cost and its better performance on some views. Crowd and Steady are for recorded analysis. A live runner rejects these flags. No identity matching, recognition or appearance history is used.

## Protocol and data boundaries

1. Development used the Budapest passage and Bochum waiting clips. Joint assignment of strong and weak candidates lost two market exits, so established tracks now get priority. The three original test clips had known v1.0 results and are reported as a **regression check**. Their bytes, labels, zones, lines and timing are unchanged. The 54-second later window is separate. Scores on the new views do not enter the 20-crossing denominator.
2. Five new supermarket excerpts were marked visually before prediction. They cover two commissary entrance views, the Kirtland queue and two shots from one archival USDA film. The totals called doorways and checkouts split this first set. The latter includes a cross-aisle line alongside a queue zone. It does not measure arrivals. The dashboard and videos show the Crowd run, including failures.
3. After observing the false crossings, a second experiment added persistence. Only the two development clips were used to compare the stricter 0.25 s / 6% setting and the 0.20 s / 4% setting. With the M detector these matched 15 and 16 of 18 development events respectively, both with no extras. Earlier scenes are retrospective checks for this experiment. Two more clips at Camp Humphreys and Camp Pendleton form a final unseen check of the frozen settings. Its one crossing and two register observations are far too small to estimate generalization.
4. An AI assistant reviewed frame sequences to label events and instantaneous zone presence, including estimated foot positions through occlusions. These are visual estimates without external human review or persistent identity labels. All results are event-level. There is no validated ID-switch rate, site occupancy or customer wait time. Individual cameras have short shots, sometimes stabilized or cropped. They are documentary or archival recordings of real sites. No installation at these stores is claimed.
5. Match within camera and direction, one-to-one, within ±1 s inclusive. Maximize valid pairs then minimize total timing error. An unmatched prediction near an already-used valid reference is a duplicate. Other unmatched predictions are false events. Each counts once. Undefined ratios stay null. Absolute directional errors sum per-camera discrepancies. Zone MAE uses all whole seconds including zero. Peak time compares first measured frame peak with first visual sample peak. The alert reference uses the same threshold and hold on whole seconds. Observed time spans first to last presentation time in each epoch. See [scoring code](../storeflow/evaluate.py) and the error lists in each JSON.

## Reproduce

With Python 3.12, review [model rights](../NOTICES.md) before the separate model downloads.

```sh
make setup
make model crowd-model
make evaluate-crowd
make crowd INPUT=web/sample/checkout.mp4 CONFIG=configs/checkout.json
make steady INPUT=web/sample/entrance.mp4 CONFIG=configs/entrance.json
```

To rerun association and scoring without downloading models, use the matching release’s Measurements.zip in a clean checkout after `make setup`. Verify the release hashes, then run the following from the repository root.

```sh
mkdir -p outputs
unzip -jn Measurements.zip 'detections/*.json' -d outputs
.venv/bin/python -m storeflow.benchmark
```

The 26 cache files contain numeric detector outputs on the 13 masked sources. Cached inference timing still describes the original runs. For a fresh measurement use `make evaluate-crowd` with both models. Run `.venv/bin/python -m storeflow.benchmark --tables` to regenerate the chart and tables from the checked-in evidence without weights. Without either flag the benchmark can use cached model outputs from its own previous runs. The camera configuration JSON is read separately from reference labels. The scoring stage checks geometry and the exact time grid. Each result records the clip and model hashes, event log, sample audit, configuration and timing.

The original six and first five supermarket recordings were decoded on standard GitHub-hosted Linux runners with pinned ONNX Runtime CPU. See the [first run](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/actions/runs/52973237992) and [supermarket run](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/actions/runs/52973616681). Their numeric boxes are preserved separately on tags `storeflow-boxes-1-original` and `storeflow-boxes-1-supermarket`. The final two ran on a shared AMD EPYC 9V74 cloud CPU. Timing includes contention and will vary by machine. Comparing two paths within the same camera is most informative. Replay and video rendering use saved measurements.

## Stream retest

The dashboard and video retain the original 125-second loopback trace (32 frames during the interruption, 1.18 s from restoration to usable frame). These are new runs with YOLOX-Tiny at 3 FPS per source on an AMD EPYC 9V74 cloud machine. The optional M detector ran only on recordings. Each live test used three warmup calls, ONNX Runtime CPU, MediaMTX v1.15.6 and 960 × 540 input. See [clock definitions](../results/live.md).

|Run|Camera|Processed / decoded|Dropped|Effective FPS|Inference p50 / p95 ms|Decode to result p50 / p95 ms|Peak RSS / disk MiB|
|---|---|---:|---:|---:|---:|---:|---:|
|[Single](../results/crowd/live-single.json)|door|361 / 374|13|2.89|186 / 400|207 / 479|315.0 / 20.5|
|[With competing work](../results/crowd/live-failure.json)|door|286 / 338|52|2.29|247 / 724|301 / 811|384.2 / 45.6|
|[With competing work](../results/crowd/live-failure.json)|queue|315 / 360|45|2.52|245 / 648|279 / 742|384.2 / 45.6|
|[Dedicated drill](../results/crowd/live-isolated.json)|door|336 / 341|5|2.69|206 / 344|217 / 489|385.6 / 45.9|
|[Dedicated drill](../results/crowd/live-isolated.json)|queue|368 / 374|6|2.94|198 / 370|207 / 432|385.6 / 45.9|
|[Stalled publisher](../results/crowd/live-stuck.json)|door|36 / 37|1|2.00|235 / 366|246 / 530|372.7 / 8.1|
|[Stalled publisher](../results/crowd/live-stuck.json)|queue|52 / 53|1|2.89|186 / 363|219 / 447|372.7 / 8.1|

The first 125-second two-camera test **failed** the continuous-secondary criterion. Video processing and browser checks were running concurrently. The second feed processed 24 frames while the first publisher was down, yet it also logged three gaps during the run. The first feed recovered 1.86 seconds after restart. No attempt was made to reconstruct missing crossings.

With other compute jobs stopped, the repeated 125-second drill logged stopped 27.00 s, gap 27.03 s, restored 37.21 s, recovery 38.72 s. The source was unavailable for 10.21 s and the application reported the first feed offline for 11.69 s. The first usable frame arrived 1.51 s after restoration. The second feed processed 31 frames while the first publisher was down. Occupancy remained unknown.

The single-stream run lasted 125 seconds. A separate 18-second stuck-source check resumed 1.17 s after restoration while 13 frames passed on the other feed. Reproduce with `make failure-demo`, `.venv/bin/python -m storeflow.live --demo --single --duration 125` and `make stuck-demo`. Host contention is variable. Reserve CPU capacity for the readers and test the live workload separately from offline imports. These are loopback timings and exclude camera-to-display latency.
