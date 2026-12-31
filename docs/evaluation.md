# The second crossing beside the sign

[Updated crowd and supermarket evaluation](crowd.md) · [Original counts](../results/README.md) · [One-setting diff](../results/diff.json) · [Evidence files](../results/) · [RTSP timing](../results/live.md)

![Two views of overlapping visitors in a market passage](images/comparison.png)

In **Market passage**, two visitors walk right together. At 3.4 s both runs count the first passage. At 3.6 s the next track is at the line. That box disappears for two frames. At 3.9 s the adjusted tracker has recovered track 19 across the line. The baseline has lost track 20 and registers no second passage. Inspect the same timestamps in **Track review** with paths enabled.

The association gate is the minimum overlap of the predicted and observed boxes, measured as intersection over union (IoU). A stricter 0.45 gate rejects weak matches between nearby people. At 0.30 the tracker can consider more candidates after brief losses. The trade-off is that neighboring people can be linked incorrectly. These are temporary track numbers. There is no independent identity audit.

The baseline also misses a rightward passage at 23.0 s when a visitor walks behind two others. The adjusted run matches **8 of 8** passages on this 30-second development clip, up from **6 of 8**. It still raises five review flags near the line. A flag is an invitation to inspect a possible break, even when totals agree.

## What failed on other footage in v1.0

| Check | Observation | Decision for a site pilot |
|---|---|---|
| Different aisle, normal light | Both runs miss all four crossings, even though the adjusted zone error is 0.185 people. Several visitors enter from behind a wall, leaving little approach visible. | Make sure the camera sees feet and the approach on both sides of the segment. Validate passage and presence separately. |
| Artificially darkened footage | Two of seven crossings match. Both runs miss the sampled alert. | Review an actual evening or IR recording before approving night use. |
| Group leaving together | Matches rise from three to four of nine. Each run also counts one spurious reverse crossing. | Move the measurement away from the crowd or use a clearer view. |
| Controlled waiting area | The adjusted run raises one alert at 20.9 s but its first peak is 9 at 20.6 s. The sampled visual peak is 10 at 23 s. The baseline reaches 10 at 22.9 s. | For this view the stricter gate is better for peak estimation. Both gates average 0.321 people absolute error over 28 samples. Test whichever metric drives a decision. |

The adjusted run matched **6 of 20** on the three held-out clips. Fourteen misses and one false passage make this unsuitable for unattended customer totals. Both settings reported one of two sampled reference alerts with no extra alert. This small sample cannot establish a false-alert rate. The demonstration uses 0.30 for directional recall and reports the queue regression separately. The two cameras do not have full coverage or known starting occupancy.

## Protocol

1. Use the market and waiting area for development, including exploring segment placement, masking and association thresholds. Freeze both variants before scoring normal, dim and stress. A separate later window was added after seeing the three-clip results to check how the original calibration travels in time. It uses exactly the original geometry and settings. Its score is kept out of the three-clip total. These clips share locations and some participants. See [footage and reference provenance](footage.md).
2. Decode the published MP4 files in presentation order. Run YOLOX-Tiny once on each masked frame and send the same boxes and timestamps to both trackers. Store the media SHA-256, configuration, predictions and unmatched errors in [each result file](../results/). Keep annotation counts separate from inference.
3. The original two-stage tracker predicts the next box from a smoothed center velocity. A minimum-cost assignment associates high-confidence boxes first, then uses lower-confidence ones to sustain existing tracks. Duplicate suppression and finite expiry limit repeat IDs. Two sightings are required and six missed frames are tolerated. Anchors are bottom center. A transition must cross the finite segment with points on opposite stable sides outside a normalized 0.012 band. No elapsed-time cooldown suppresses a valid return trip.
4. Match within camera and direction at ±1 s inclusive. One-to-one assignment maximizes valid matches then minimizes total absolute timing error. A reference without a pair is a miss. An unmatched prediction within tolerance of any same-direction reference is a duplicate, otherwise an unrelated false crossing. Count each once. Precision is matches divided by predictions. Recall is matches divided by references. F1 is twice the matches divided by the sum of reference and predicted counts. Undefined divisions are null. Aggregate by summing event counts first. Directional absolute errors sum clip-level absolute differences. No ID-switch rate is inferred from anonymous trajectories.
5. Compare the stable zone count against visual readings at each whole second, including zero. MAE is the average absolute error in people. Report the first peak across model frames and the first peak among reference samples. A timing difference can include sampling error or a different peak height. Time observed is summed between consecutive frame timestamps in each epoch. A 30-second, 10 FPS recording therefore contributes 29.9 observed seconds and zero missing seconds.
6. Apply the same threshold and two-second hold to reference samples. The waiting experiment uses five people. The other clips use three. Match alert firing times one-to-one within one second. Short changes between reference samples can be missed. At the waiting area the adjusted alert remained active when the recording ended. The zone measures presence, including passersby. Occupancy reconciliation and U-turns are covered by deterministic tests. Neither is a verified field measurement.

Run `make setup`, `make model` and `make evaluate`. The [diagnostic CLI](diagnosis.md) handles an authorized local recording. Calibrate against development evidence, then use new examples before making a field claim. RTSP replay is a separate transport test with different timing.

## Same camera, next 54 seconds

Both trackers matched all five visual reference passages in [the next interval](../fixtures/later.mp4). Both produced six predictions, including a second exit at 29.0 s near the 28.5 s reference. Under the matching rule it counts as one duplicate. Both also fired an alert at 39.4 s unsupported by the sampled references. This was a market aisle, where a group could occupy the polygon without waiting for service.

There is a useful difference between recognizing the two passages near the sign in the original clip and improving on additional material. On this later window both settings had 83.3% precision and 100% recall for five references. The adjusted zone error increased slightly, from 0.259 to 0.278 people over 54 samples. Two near-endpoint judgments remain uncertain. This check reuses the recording and cannot demonstrate generalization to another site.
