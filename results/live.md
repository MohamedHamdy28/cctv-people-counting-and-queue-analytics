# Measured RTSP throughput

![Frame counts around the interruption](live.svg)

A single YOLOX-Tiny ONNX session serves both cameras. Latencies are milliseconds, p50 / p95. FPS includes connection setup and outages. The input rate was 4 FPS per feed.

| Run | Camera | Seconds | Processed / decoded | Dropped | FPS | Inference | Processing | Decode to result |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Single | door | 25.04 | 96 / 97 | 1 | 3.83 | 172.9 / 268.5 | 174.7 / 268.7 | 183.1 / 297.3 |
| Disconnect | door | 125.00 | 413 / 455 | 42 | 3.30 | 200.8 / 375.2 | 201.0 / 376.3 | 256.8 / 500.5 |
| Disconnect | queue | 125.00 | 469 / 497 | 28 | 3.75 | 193.1 / 379.8 | 193.5 / 382.1 | 237.7 / 474.4 |
| Stall | door | 18.00 | 49 / 50 | 1 | 2.72 | 215.5 / 289.3 | 216.0 / 289.7 | 256.9 / 442.4 |
| Stall | queue | 18.00 | 68 / 69 | 1 | 3.78 | 196.4 / 294.5 | 196.8 / 294.8 | 214.1 / 348.3 |

The publisher was down for **10.41 s**. The entrance reader detected loss after 0.013 s. A fresh frame arrived 1.02 s after restart. The flagged gap lasted 11.42 s. Checkout processed **41 frames** while the entrance publisher was down.

| Trial | Sampled RSS peak (MiB) | Sampled data peak (MiB) |
|---|---:|---:|
| [Single](live-single.json) | 340.85 | 10.47 |
| [Disconnect](live.json) | 428.98 | 103.20 |
| [Stall](live-stuck.json) | 408.33 | 16.80 |

AMD EPYC 9V74 80-Core Processor with a 4-core CPU quota. ONNX Runtime 1.23.2 CPU, 416 × 416 model input. Local simulated streams only. [Boundaries and reproduction](../docs/live.md).
