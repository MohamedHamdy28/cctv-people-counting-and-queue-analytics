# Elevated camera benchmark · v1.3

**The busy aisle improved on the development clip only.** The new rule recovered six estimated passages without an extra count in the same masked recording used in v1.2. The following minute had two matches, two misses and three extras under both rules. We would still require a manual count for this camera.

[Public scores](public.json) · [Local aggregates](local.json) · [Reproduction and sources](../../docs/lane.md) · [Original 15 recordings](../guard/README.md)

## Counting results

One-to-one assignment maximizes the number of correct directions within ±1 s, then minimizes total timing error. An extra is any unmatched prediction, including a duplicate. A review flag does not count. Labels are AI-assisted estimates of crossing time. They are especially uncertain when a car, cart or another shopper obscures the feet. These are separate camera checks. Several rows reuse footage, and adding the rows together would double count events.

| View and interval | Labels | Guard matched | Guard extra | Assist matched | Assist extra | Missed with assist |
|---|---:|---:|---:|---:|---:|---:|
| D06, 100 s masked, development | 6 | 0 | 0 | 6 | 0 | 0 |
| D06, same frames before masking | 6 | 5 | 2 | 5 | 2 | 1 |
| D06, following minute before masking | 4 | 2 | 3 | 2 | 3 | 2 |
| D06, both intervals joined before masking, 160 s | 10 | 7 | 5 | 7 | 5 | 3 |
| D23, quieter grocery aisle, 120 s masked | 2 | 2 | 0 | 2 | 0 | 0 |
| Housewares, two adjacent lines on one 65 s recording | 6 | 3 | 3 | 3 | 3 | 3 |
| USDA supermarket entrance with carts, elevated view, 10 s | 0 | 0 | 0 | 0 | 0 | 0 |
| Accelerated overhead grocery aisle, 6.4 + 3.4 s | 7 | 0 | 0 | 0 | 0 | 7 |

The busy recording has four inward and two outward labels. All six new counts are motion estimates without a person trajectory. Guard already accepted counts before privacy masking, so assistance did not add any. The chronological follow-up used the same camera, line and settings. One shopper paused astride the line. The labeling time for that entry is particularly uncertain. Treat this as a small temporal check on one camera. The combined 640-frame replay includes the motion transition across the join and keeps the tracker running.

**Cart test.** In the [elevated entrance recording](../../fixtures/forecourt.mp4), no complete passage through the door is verifiable. Recall is undefined. A second, vertical line on the same ten seconds tests transverse movement. Guard missed both people with zero extras. That line is outside the supported orientation for assistance. A short area near the door had mean absolute error of 1.10 people across ten samples. The person at the door was there at startup. The two accelerated overhead shots show a separate internal aisle, including two people pushing wheeled carts. All seven crossings went uncounted. Neither result establishes recall for cart users entering a store.

**Earlier regression checks.** Replaying detections for the 15 original public recordings reproduced the published Guard results. Four supermarket doorway clips still gave 6/9 with zero extras, the crowded group 8/9 with one extra and the 62-second Ljubljana supermarket gate 3/8 with three extras. Three checkout zones had 1.33 people mean absolute error over 18 samples. That gate is near customer height. Those settings do not enable lane assistance. No new queue method was introduced.

## How sensitive is the improvement?

| Change to the D06 development experiment | Matches out of 6 | Extras |
|---|---:|---:|
| Published protocol, ±1 s | 6 | 0 |
| Same estimates, ±0.75 s | 4 | 2 |
| Same estimates, ±0.5 s | 2 | 4 |
| Masked detections with motion measured on original pixels, ±1 s | 4 | 1 |
| Split the masked recording at 50 s and restart both halves, ±1 s | 3 | 0 |

Two estimates landed exactly at the one-second limit. Tighter matching counts unmatched predictions as extras even when a nearby person crossed. The mixed-input row is a diagnostic that deliberately feeds the algorithm two versions of the scene. This change **introduced an extra count** compared with zero for Guard on the masked detections. It shows that pixels used to measure motion matter. Moving privacy masks, resizing and encoding can all affect results. We cannot attribute the gain to improved tracking.

In the first 50 seconds Guard held no proposal and the system flagged three pulses for review without counting them. The second half contained one held proposal and three motion estimates. The split lowers matches from six to three. Keep clip length and cut points fixed during any comparison.

**Rejected approach.** Simply adding eligible movement to normal counts on the two public housewares lines raised extras from three to seven, with three matches either way. The final rule puts those four signals in review. The housewares view informed that decision, so it is a development control. The quieter grocery view produced no additional counts. The published table preserves all existing false counts.

**Data keys.** In [local.json](local.json), busy and grocery are the original masked views. Original and next refer to D06 before masking. Continuous joins those intervals, cross mixes detections and motion for diagnosis, first and second independently replay the two halves, and na and nb are the two accelerated shots. Only aggregate scores are provided for restricted recordings.

## Processing time

The [fresh entrance run](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/actions/runs/52988716211) used YOLOX-M on an AMD EPYC 9V45 CPU. Decoding and detecting 60 frames took 19.23 s, or 3.12 fps. Median detection took 316 ms and the 95th percentile took 321 ms. Peak process memory was 481 MiB. This excludes tracking, optical flow and exports. The 6 fps source runs faster than this offline detector.

On a separate shared four-vCPU AMD EPYC 9V74 host, decoding and computing motion alone took 59.44 s for the 400 masked D06 frames and 70.76 s for the 480 D23 frames. Competing jobs affected both runs. Do not combine speeds from the two machines. The live tests use Tiny and no lane assist.

## Live reliability

Paired loopback runs use two independent readers, 3 fps sources, YOLOX-Tiny and the same four-vCPU quota. The first stream shows a market doorway. The second shows a waiting area. Effective fps includes interruption time. All durations below are seconds. The other frames column shows how many frames the second feed processed during the planned interruption.

| Run | Door / waiting fps | Dropped frames | Source down | Recovery after restoration | Other frames | Peak MiB | Check |
|---|---|---|---:|---:|---:|---:|---|
| [Loaded pair, 125 s](live-failure.json) | 2.28 / 2.55 | 37 / 50 | 10.56 | 1.51 | 28 | 387 | Fail |
| [Single feed, 125 s](live-single.json) | 2.92 | 7 | – | – | – | 313 | Pass |
| [Stalled stream, 18 s](live-stuck.json) | 1.94 / 2.83 | 2 / 2 | 4.28 | 1.18 | 13 | 373 | Pass |
| [Separate pair, 70 s](live-isolated.json) | 2.43 / 2.93 | 6 / 4 | 10.29 | 1.50 | 31 | 384 | Pass |

The loaded drill overlapped inference tests and media rendering. The application identified signal loss after 0.32 s and recorded an 11.75 s gap. The run **failed** because of one extra gap on the waiting feed and three additional gaps on the door feed. The shorter retest ran after those other jobs finished. The acceptance check requires the exact sequence of stop, gap, restoration and recovery and continued processing on the second camera. A short test cannot establish shift-long reliability. The dashboard and walkthrough use their original recorded interruption trace.

Run the same drills after [live setup](../../docs/live.md) with the following commands, saving each trace before the next run. Host load and operating-system timing affect the results.

```sh
.venv/bin/python -m storeflow.live --demo --failure --duration 125 --down 10
.venv/bin/python -m storeflow.live --demo --single --duration 125 --down 10
.venv/bin/python -m storeflow.live --demo --stuck --duration 18 --down 4
.venv/bin/python -m storeflow.live --demo --failure --duration 70 --down 10
```
