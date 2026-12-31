# Measured RTSP throughput

![Frame counts around the interruption](live.svg)

Two local publishers sent real recordings of a market passage and an outdoor waiting area. One YOLOX-Tiny ONNX session served both feeds. Latencies are milliseconds, p50 / p95. Effective FPS includes connection setup and outages.

Each clip plays forward once. The duration factor gives the playback seconds per recorded second. Slow playback can hold the same source frame across successive timestamps. The test measures stream recovery and processing speed. Both views have partial coverage, so occupancy stays unknown.

| Run · input FPS | Camera | Duration factor | Seconds | Processed / decoded | Dropped | Effective FPS | Inference | Processing | Decode to result |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Single · 4 | Market passage | 1.000× | 25.00 | 96 / 97 | 1 | 3.84 | 174.6 / 324.3 | 176.7 / 325.8 | 202.8 / 403.8 |
| Stall · 4 | Market passage | 1.000× | 18.00 | 50 / 50 | 0 | 2.78 | 173.3 / 342.4 | 174.1 / 343.7 | 225.6 / 442.7 |
| Stall · 4 | Waiting area | 1.000× | 18.00 | 68 / 69 | 1 | 3.78 | 158.9 / 301.1 | 159.2 / 302.7 | 175.9 / 433.5 |
| Stress · 4 | Market passage | 4.300× | 125.00 | 386 / 453 | 67 | 3.09 | 215.3 / 453.8 | 216.9 / 454.9 | 281.4 / 610.9 |
| Stress · 4 | Waiting area | 4.607× | 125.00 | 426 / 497 | 71 | 3.41 | 214.4 / 433.0 | 215.2 / 433.4 | 288.7 / 571.2 |
| Disconnect · 3 | Market passage | 4.300× | 125.00 | 325 / 340 | 15 | 2.60 | 219.2 / 458.6 | 220.4 / 459.8 | 250.5 / 549.8 |
| Disconnect · 3 | Waiting area | 4.607× | 125.00 | 360 / 374 | 14 | 2.88 | 217.8 / 427.8 | 219.0 / 428.3 | 234.9 / 526.4 |

The market publisher was down for **10.58 s**. The reader detected loss after 0.031 s. A fresh frame arrived 1.18 s after restart. The flagged gap lasted 11.72 s. The waiting area processed **32 frames** during the interruption.

In the separate stall test, the reader detected the silent feed after 0.972 s. The waiting area processed **17 frames** before the replacement publisher came online.

At 4 FPS per camera, the two-stream disconnect drill discarded 138 of 950 decoded frames (14.5%). At 3 FPS it discarded 29 of 714 decoded frames (4.1%). These are separate trials on a shared CPU. Other work varied between runs, so the difference cannot be attributed to frame rate alone.

| Trial | Sampled RSS peak (MiB) | Sampled data peak (MiB) |
|---|---:|---:|
| [Single](live-single.json) | 312.34 | 5.68 |
| [Stall](live-stuck.json) | 375.63 | 9.50 |
| [Stress](live-4fps.json) | 400.84 | 54.11 |
| [Disconnect](live.json) | 407.85 | 45.83 |

AMD EPYC 9V74 80-Core Processor with a 4-core CPU quota. ONNX Runtime 1.23.2 CPU. Each feed was 960 × 540 pixels with 416 × 416 model input. 3 warm-up calls per run. Local network simulation only. [Boundaries and reproduction](../docs/live.md).

Recordings by Elekes Andor and by Krisztina Kónya, Ann Katrin Boomers and Anna Sieben, cropped, muted, privacy-filtered and retimed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Sources and credits](../web/CREDITS.txt).
