# Diagnose a missed crossing

Use an authorized fixed-camera MP4, up to three minutes and 512 MiB. Run `make setup` and `make model` before the first diagnosis. This command reruns the real market passage example from the repository root.

```sh
.venv/bin/python -m storeflow.diagnose web/sample/door.mp4 \
  --config configs/door.json --baseline 0.45 --reference fixtures/door.json
```

Open `comparison.mp4` in the printed directory and pause at 00:03.9. Two visitors pass the sign together. The left counter records one passage in this interval. The right counter records two. Follow each temporary ID across the line and check both directions separately. The left pane uses the baseline association threshold. The right pane uses the adjusted threshold from the configuration. A lower threshold allows a match with less overlap, which can also link neighboring people incorrectly.

## Run on another camera

1. Calibrate the line and queue zone against the exact recording. Save the JSON configuration. Set `synthetic` to reflect the source. For an unknown starting headcount, use `initial: null` and `coverage: false`.
2. Set the adjusted `iou` in that file. Pass the original value with `--baseline` (default 0.45). Both values must be greater than zero, at most one and different.
3. Supply an optional independent reference file. Label every crossing in the clip with seconds from its first frame. Use `entry` for movement along the configured arrow and `exit` for the reverse. For example, a reference for camera `door` could contain these two events.

```json
{
  "camera": "door",
  "crossings": [
    {"t": 3.42, "kind": "entry"},
    {"t": 6.72, "kind": "exit"}
  ]
}
```

A supplied camera ID or oriented line must match the configuration. An empty crossing list declares zero observed crossings. Omit `--reference` for an unscored run. Keep original footage, calibration and labels private.

## Read the outputs

Each execution creates a separate ignored `outputs/<id>/` directory. Its files can contain sensitive video and timestamps. The command never modifies the bundled dashboard or training data.

| File | Meaning |
| --- | --- |
| `comparison.mp4` | Silent H.264 with both annotated views on the same presentation timeline |
| `baseline.json`, `adjusted.json` | Full validated camera settings, including defaults |
| `diff.json` | Association IoU in baseline, adjusted order |
| `diagnosis.json` | Recording and model hashes, timings, events, counts and paired errors |

YOLOX-Tiny runs once per decoded timestamp. The two fresh trackers receive the same ordered detections, camera geometry and counting rules. A second decode renders the comparison. The command checks frame timestamps and the source hash. Independent references enter only the scoring step.

Matching maximizes one-to-one same-direction pairs within ±1 second and then minimizes total timing error. Unmatched predictions within tolerance of a same-direction label are duplicates. Other unmatched predictions are false crossings. The report includes timestamps for missed and unmatched events. Undefined ratios and unscored metrics are JSON `null`. A correct total can hide two offsetting errors. Review uncertain intervals and test on an independent recording before changing the operating threshold.
