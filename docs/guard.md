# What happens when a cart hides someone's feet?

[Watch the comparison](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases/download/v1.2.0/Supermarket.mp4) · [Directional and zone results](../results/guard/README.md) · [Separate timing check](../results/guard/timing.md) · [Public footage](recordings.md) · [Earlier cameras](supermarkets.md) · [Longer elevated CCTV checks](cctv.md)

At McChord a temporary track jumps from the foreground to someone behind a cart. Its lower edge moves from roughly 96% to 74% of the frame height in 0.1 s. Crowd counted an exit at **3.6 s**, an entry at 4.6 s and a second exit at 4.8 s. The visual reference has no exits. Open **Store entrance** in the replay, choose **held for review** and select 3.6 s. Compare the box with the edge of the entrance mat.

The original 10-second clip had four estimated entries. Crowd produced nine entries and four exits. Three matched within one second. Guard counted two entries and no exits. Both matched, while two estimated entries remained missed. **Eleven proposals require review, including one that previously matched.** The hard case is still the obscured group near six seconds. A person can pass the line without supplying enough evidence for an automatic count. Zero extras in this clip does not imply a complete count.

## How the decision works

Guard is an optional offline crossing rule. The [configuration difference](../results/guard/diff.json) leaves person detections, temporary IDs, tracker association, queue logic and camera geometry unchanged. It cannot repair a broken ID or see through a cart. In particular, these results do not measure ID switches. They measure how often a line event was right, missed or additional.

1. Crowd proposes a finite-segment transition after the anchor has passed the far side of the dead band. The observations include tentative starts, exclude predictions and never cross camera epochs.
2. Look up to 0.5 s either side. Require observations before and at or after the proposal, at least four observations in total. Allow a pause in the dead band. The median approach position cannot be beyond the destination band and the median departure position must be on the new side.
3. Project vertical anchor movement onto the line normal. A jump above the larger adjacent body height times `0.10 + min(elapsed_seconds, 0.15)` is suspect. This heuristic catches a common failure when a truncated person box suddenly grows or switches to a neighbor. A purely vertical gate counts horizontal motion and receives no vertical jump penalty. Fast motion, moving cameras and sparse sampling can defeat this test.
4. A held observation alone cannot arm a reverse crossing. Another observation beyond the band can arm it immediately. There is no fixed cooldown. Reconstruct counts at the original confirmation times. After a held event, occupancy becomes unknown even if a starting count was provided.

See [implementation](../storeflow/guard.py), [deterministic motion tests](../tests/test_guard.py) and the [event log](../web/sample/entrance-events.csv). Hold reasons are hypotheses. Check the source before adding anything to reported totals. A review flag is neither an extra person nor proof of an error.

## How to read the experiment

The old recordings are regressions. The McChord failure informed development. The first verification pass allowed a return after a single unverified observation. A deterministic gap-and-spike test reproduced the error. The rearming check removes that failure. Comparisons use the previous references unchanged, including two approximate crossing times behind carts. The development views are the Budapest market and the Bochum waiting experiment. Use the longer recordings as the separate test. Gates, visual labels and decision rules were set before scoring them. Labels are AI-assisted estimates with no independent human adjudication.

Only pair events from the same recording and direction within one second. Maximize pair count then minimize timing error. Extra predictions include duplicates near an already matched label and all other unmatched predictions, exactly once. A held proposal is excluded from predictions. Its reference still counts as missed if nothing else matched. Absolute directional errors are summed per camera to prevent cancellation. No visit counts are combined across views.

- **Four original supermarket doors.** Extra events fell from 10 to 0. Precision rose from 41% to 100% on only six guarded predictions. Recall fell from 78% to 67%. F1 increased from 0.538 to 0.800.
- **Three difficult repeat clips.** The busy group retained eight of nine matches and went from three extras to one. The normal clip lost one true match. The dim clip was unchanged. Overall matches fell from 16 to 15 of 20 and extras fell from three to one. Choose Crowd if missed visits matter most.
- **Ljubljana supermarket entrance, 62 s.** Guard reduced extras from four to three, but also lost a match. F1 fell from 0.500 to 0.429. The cart train passes across the entrance. The customer-height view, opening fade and delayed confirmations remain difficult. This is separate from the original four doors.
- **Elevated housewares aisle, 65 s.** Crowd matched four of six with seven extras. Guard matched three with three extras. The guarded total happens to equal six. Half of those six events were unmatched, so totals alone would be misleading.
- **Zones.** Same person tracks, stable anchors and observations in both runs. Sample once per whole second from zero, including startup. The original checkout MAE remains 1.33 people over 18 samples. The larger reports give peak timing, false and missed alerts and usable duration. Movement through a zone can include people who are not waiting.

### Confirmation versus contact with the line

All primary scores use confirmation time, including the older results. For example, at Ljubljana an estimated crossing near 40.86 s was confirmed at 41.83 s. The reference is 40.1 s. Slow movement through a dead band can generate both a miss and an extra. The [post hoc timing diagnostic](../results/guard/timing.md) holds all decisions and tolerances fixed and compares estimated geometric times. It changes Ljubljana's Guard pairing to five matches and one extra without changing any of the six counts. The timestamp estimate is a linear interpolation between observed positions. A track switch or a long gap can make it unreliable. Do not interpret this analysis as a new accuracy test.

### Reproduce

From a source checkout run `make setup`. For a model-free rerun download [Measurements.zip](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases/download/v1.2.0/Measurements.zip) to the working directory.

```sh
unzip -jn Measurements.zip 'detections/*.json' -d outputs
make evaluate-guard
```

The archive includes detections from both models for the 13 repeat inputs and YOLOX-M detections for two new recordings. It contains no weights. Reuse is keyed by clip and model SHA-256 and the low cutoff. A baseline mismatch aborts the cached comparison. For fresh inference, check [artifact rights](../NOTICES.md), then run `make crowd-model` and `.venv/bin/python -m storeflow.guard_benchmark --fresh`. This runs on every frame of the distributed MP4 files. Host timing will change. Use a clean checkout to preserve previous measurements. The published new detections were generated by [this CPU run](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/actions/runs/52983015850). The wall-clock figures include decoding and detection only.

To verify authorized local footage, use the same camera geometry in the configuration and label file, with a sample at each whole second. See [an example](../fixtures/carts.json).

```sh
.venv/bin/python -m storeflow.verify_recording web/sample/carts.mp4 --config configs/carts.json --reference fixtures/carts.json
```

This command processes the video once and prints aggregate JSON for both decisions without writing video or trajectories. For a full operator report run `make guard INPUT=web/sample/carts.mp4 CONFIG=configs/carts.json`.

## Live reliability retest

Guard uses later observations and is unavailable live. The following loopback runs used YOLOX-Tiny, ONNX Runtime CPU, 960 × 540 feeds at 3 fps, a four-vCPU quota on AMD EPYC 9V74 and competing jobs. These figures describe the shared environment. The dashboard and overview retain the original recorded interruption. They show that run's own clocks.

|Run|Processed FPS|Dropped frames|Peak RSS / disk MiB|Observation|
|---|---|---|---|---|
|[Single, 125 s](../results/guard/live-single.json)|2.34|82|317 / 20|Below input rate|
|[Two feeds, 125 s](../results/guard/live-failure.json)|2.26 / 2.38|53 / 71|389 / 46|31 frames on the second feed during the planned failure|
|[Stalled input](../results/guard/live-stuck.json)|1.61 / 1.94|5 / 18|375 / 8|Returned 1.56 s after restoration|

The planned stop lasted 10.26 s. The application detected loss after 0.03 s, recorded an 11.74 s gap and received a usable frame 1.51 s after restoration. **Both feeds also experienced an unplanned gap of about 1.1–1.2 seconds near 88 s.** The loaded host could not sustain all input frames. Each trace separates inference, processing and decode-to-result latency from presentation. See [test commands and older isolated results](crowd.md#stream-retest). Reserve compute per camera and test the intended installation under peak load.
