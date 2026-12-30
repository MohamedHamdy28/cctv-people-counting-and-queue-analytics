# Counts against renderer labels

Each result uses the same pixels, detections and time grid within each pair. The three test scenes were held out from threshold selection. E and X are entries and exits. Values use E / X. Errors are absolute values summed per clip. Micro averages pool events.

![Crossings matched](matches.svg)

| Scene | IoU | Reference | Predicted | Errors | Precision | Recall | F1 | Miss | Duplicate | Other false |
|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| door | 0.30 | 4 / 2 | 3 / 1 | 1 / 1 | 1.000 | 0.667 | 0.800 | 2 | 0 | 0 |
| door | 0.18 | 4 / 2 | 4 / 2 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| queue | 0.30 | 0 / 5 | 0 / 5 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| queue | 0.18 | 0 / 5 | 0 / 5 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| normal | 0.30 | 4 / 4 | 4 / 4 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| normal | 0.18 | 4 / 4 | 4 / 4 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| dim | 0.30 | 5 / 3 | 5 / 3 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| dim | 0.18 | 5 / 3 | 5 / 3 | 0 / 0 | 1.000 | 1.000 | 1.000 | 0 | 0 | 0 |
| stress | 0.30 | 6 / 4 | 5 / 4 | 1 / 0 | 1.000 | 0.900 | 0.947 | 1 | 0 | 0 |
| stress | 0.18 | 6 / 4 | 5 / 4 | 1 / 0 | 1.000 | 0.900 | 0.947 | 1 | 0 | 0 |
| held-out | 0.30 | 15 / 11 | 14 / 11 | 1 / 0 | 1.000 | 0.962 | 0.980 | 1 | 0 | 0 |
| held-out | 0.18 | 15 / 11 | 14 / 11 | 1 / 0 | 1.000 | 0.962 | 0.980 | 1 | 0 | 0 |

## Presence in the marked area

Peak columns give people at first peak time in seconds. Timing error is absolute, even if the height differs. Alert counts use reference / predicted / false / missed. Duration uses observed / missing seconds.

| Scene | IoU | Samples | MAE | Reference peak | Predicted peak | Timing error | Alerts | Duration |
|---|---:|---:|---:|---|---|---:|---|---|
| door | 0.30 | 200 | 0.185 | 2 at 4.3 | 2 at 4.6 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| door | 0.18 | 200 | 0.185 | 2 at 4.3 | 2 at 4.6 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| queue | 0.30 | 200 | 0.120 | 5 at 10.0 | 5 at 10.3 | 0.300 | 1 / 1 / 0 / 0 | 19.9 / 0.0 |
| queue | 0.18 | 200 | 0.120 | 5 at 10.0 | 5 at 10.3 | 0.300 | 1 / 1 / 0 / 0 | 19.9 / 0.0 |
| normal | 0.30 | 200 | 0.225 | 2 at 3.2 | 2 at 3.5 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| normal | 0.18 | 200 | 0.225 | 2 at 3.2 | 2 at 3.5 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| dim | 0.30 | 200 | 0.210 | 3 at 8.7 | 3 at 9.0 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| dim | 0.18 | 200 | 0.210 | 3 at 8.7 | 3 at 9.0 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| stress | 0.30 | 200 | 0.330 | 2 at 4.8 | 2 at 5.1 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| stress | 0.18 | 200 | 0.315 | 2 at 4.8 | 2 at 5.1 | 0.300 | 0 / 0 / 0 / 0 | 19.9 / 0.0 |
| held-out | 0.30 | 600 | 0.255 | — | — | — | 0 / 0 / 0 / 0 | 59.7 / 0.0 |
| held-out | 0.18 | 600 | 0.250 | — | — | — | 0 / 0 / 0 / 0 | 59.7 / 0.0 |

[Method and limitations](../docs/evaluation.md) · [RTSP measurements](live.md)
