# Original IoU comparison against AI-assisted visual labels

For the expanded benchmark see [crowd results](crowd/README.md).

Each result uses the same pixels, detections and time grid within each pair. The held-out total covers normal, dim and stress. Later is a separate time window with the development camera calibration frozen. All clips share venues with development footage. Zone counts are sampled once a second. E and X are entries and exits. Values use E / X. Errors are absolute values summed per clip. Micro averages pool events.

![Crossings matched](matches.svg)

| Scene | IoU | Reference | Predicted | Errors | Precision | Recall | F1 | Miss | Duplicate | Other false |
|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| door | 0.45 | 6 / 2 | 4 / 2 | 2 / 0 | 1.000 | 0.750 | 0.857 | 2 | 0 | 0 |
| door | 0.30 | 6 / 2 | 6 / 2 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| queue | 0.45 | 10 / 0 | 7 / 1 | 3 / 1 | 0.875 | 0.700 | 0.778 | 3 | 0 | 1 |
| queue | 0.30 | 10 / 0 | 8 / 1 | 2 / 1 | 0.889 | 0.800 | 0.842 | 2 | 0 | 1 |
| normal | 0.45 | 4 / 0 | 0 / 0 | 4 / 0 | — | 0.000 | 0.000 | 4 | 0 | 0 |
| normal | 0.30 | 4 / 0 | 0 / 0 | 4 / 0 | — | 0.000 | 0.000 | 4 | 0 | 0 |
| dim | 0.45 | 3 / 4 | 0 / 2 | 3 / 2 | 1.000 | 0.286 | 0.444 | 5 | 0 | 0 |
| dim | 0.30 | 3 / 4 | 0 / 2 | 3 / 2 | 1.000 | 0.286 | 0.444 | 5 | 0 | 0 |
| stress | 0.45 | 9 / 0 | 3 / 1 | 6 / 1 | 0.750 | 0.333 | 0.462 | 6 | 0 | 1 |
| stress | 0.30 | 9 / 0 | 4 / 1 | 5 / 1 | 0.800 | 0.444 | 0.571 | 5 | 0 | 1 |
| held-out | 0.45 | 16 / 4 | 3 / 3 | 13 / 3 | 0.833 | 0.250 | 0.385 | 15 | 0 | 1 |
| held-out | 0.30 | 16 / 4 | 4 / 3 | 12 / 3 | 0.857 | 0.300 | 0.444 | 14 | 0 | 1 |
| later | 0.45 | 1 / 4 | 1 / 5 | 0 / 1 | 0.833 | 1.000 | 0.909 | 0 | 1 | 0 |
| later | 0.30 | 1 / 4 | 1 / 5 | 0 / 1 | 0.833 | 1.000 | 0.909 | 0 | 1 | 0 |

## Presence in the marked area

Peak columns give people at first peak time in seconds. Timing error is absolute, even if the height differs. Alert counts use reference / predicted / false / missed. Duration uses observed / missing seconds.

| Scene | IoU | Samples | MAE | Reference peak | Predicted peak | Timing error | Alerts | Duration |
|---|---:|---:|---:|---|---|---:|---|---|
| door | 0.45 | 30 | 0.233 | 3 at 22 | 3 at 21.6 | 0.400 | 0 / 0 / 0 / 0 | 29.9 / 0.0 |
| door | 0.30 | 30 | 0.200 | 3 at 22 | 3 at 21.6 | 0.400 | 0 / 0 / 0 / 0 | 29.9 / 0.0 |
| queue | 0.45 | 28 | 0.321 | 10 at 23 | 10 at 22.9 | 0.100 | 1 / 1 / 0 / 0 | 27.9 / 0.0 |
| queue | 0.30 | 28 | 0.321 | 10 at 23 | 9 at 20.6 | 2.400 | 1 / 1 / 0 / 0 | 27.9 / 0.0 |
| normal | 0.45 | 27 | 0.222 | 2 at 7 | 3 at 21.7 | 14.700 | 0 / 0 / 0 / 0 | 26.9 / 0.0 |
| normal | 0.30 | 27 | 0.185 | 2 at 7 | 2 at 7.5 | 0.500 | 0 / 0 / 0 / 0 | 26.9 / 0.0 |
| dim | 0.45 | 28 | 0.464 | 3 at 7 | 3 at 9.0 | 2.000 | 1 / 0 / 0 / 1 | 27.9 / 0.0 |
| dim | 0.30 | 28 | 0.500 | 3 at 7 | 3 at 10.1 | 3.100 | 1 / 0 / 0 / 1 | 27.9 / 0.0 |
| stress | 0.45 | 20 | 0.600 | 5 at 0 | 5 at 0.8 | 0.800 | 1 / 1 / 0 / 0 | 19.9 / 0.0 |
| stress | 0.30 | 20 | 0.550 | 5 at 0 | 5 at 0.8 | 0.800 | 1 / 1 / 0 / 0 | 19.9 / 0.0 |
| held-out | 0.45 | 75 | 0.413 | — | — | — | 2 / 1 / 0 / 1 | 74.7 / 0.0 |
| held-out | 0.30 | 75 | 0.400 | — | — | — | 2 / 1 / 0 / 1 | 74.7 / 0.0 |
| later | 0.45 | 54 | 0.259 | 2 at 13 | 3 at 23.9 | 10.900 | 0 / 1 / 1 / 0 | 53.9 / 0.0 |
| later | 0.30 | 54 | 0.278 | 2 at 13 | 3 at 23.9 | 10.900 | 0 / 1 / 1 / 0 | 53.9 / 0.0 |

[Method and limitations](../docs/evaluation.md) · [RTSP measurements](live.md)
