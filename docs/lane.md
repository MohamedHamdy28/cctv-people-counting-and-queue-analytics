# Lane assist for recorded crossings

[Measured results and failure cases](../results/lane/README.md) · [Guard](guard.md) · [Camera references](recordings.md) · [Earlier CCTV experiment](cctv.md)

At a busy grocery aisle, boxes often ended at a basket or a shelf. Three of the six labeled crossings lacked the expected pair of foot positions even before tracking. Guard only had one proposed count to check. When that proposal failed verification, the report showed zero.

Lane assist checks whether a person near the line is moving through the aisle even when the bottom of their box is unreliable. It adds **motion estimates** on a narrow class of recordings. The result is sensitive to moving privacy masks, where a recording starts and ends, and whether Guard accepted any regular counts. Use the existing Guard setting for ordinary footage until an independent count supports changing it.

## Set up a camera

1. Use an authorized, stationary recording with a single-file lane and movement mostly up or down the image. Use at least 4 fps. Skip accelerated video, fisheye coverage, diagonal gates, side-by-side arrivals and pan or zoom.
2. Run `make crowd-model`, then `make api`. Choose **Analyze**, load a local MP4, enable **Crowd profile**, **Guard** and **Lane assist**. The verification command uses YOLOX-M. Running a different detector in the editor changes the evidence.
3. Draw a nearly horizontal line at floor level. Set the arrow toward the inside. The gate must span 10–40% of the image width, at least 32 source pixels. Its ends may differ by at most 2% of image height. Keep the foot anchor at 1.
4. Set the band height to the apparent distance from feet to upper body at the gate, as a percentage of image height. The valid range is 12–60%. Align both amber bands with walking people. Avoid including a second lane, door movement, shelf reflections or a moving vehicle.
5. Save the camera JSON and analyze a complete recording. Select each **Estimate** to inspect the video. A review flag adds nothing. A motion estimate contributes to direction totals, carries no track ID, keeps the queue and track history intact and marks occupancy unknown. Its event CSV row has quality `review`. In the summary, `lane_estimates` counts additions and `lane_reviews` counts suggestions.
6. Freeze the view, duration policy and settings before checking a separate busy period. Use an independent tally of direction and time for shoppers, groups and returns. Compare misses, extras and timing. Disable assistance if extras increase or the apparent gain disappears. The feature is off by default and requires recorded playback.

## Decisions

The [implementation](../storeflow/lane.py) reads a grayscale strip above and below the gate. It resizes the strip to 112 × 240 and samples near 4 Hz. OpenCV DIS estimates pixel movement between observations. A source interval over 0.4 s resets motion history. Out-of-order timestamps add no evidence.

- In each of the top two thirds of the calibrated height, measure the fraction of pixels moving down minus the fraction moving up. A contributing pixel must move vertically at least 6% of frame height per second, with vertical displacement at least as large as horizontal displacement in the resized strip.
- Smooth with weights 0.10, 0.25, 0.30, 0.25 and 0.10. Require at least 5% signed support in the upper band and 7.5% in the middle band, in the same direction and expected order, within three samples. Use the second qualifying interval. Reset an episode after more than one second without support.
- A confirmed person box must straddle the gate with its center inside the horizontal span within half a second. The box supports presence only. Discard motion within two seconds of an accepted count or a preceding retained pulse in either direction.
- Choose one count source per uninterrupted tracking period. Only if Guard held a proposal **and** accepted no regular crossing can the remaining motion estimates contribute to the totals. Otherwise keep those signals as review flags. A tracker restart after a recorded gap begins a new period. This decision uses the complete period. A later accepted count can change what an earlier pulse means.

The last rule prevents the four extra counts measured when movement estimates and regular crossings were added together on two housewares gates. It also causes [sensitivity to clip boundaries](../results/lane/README.md#how-sensitive-is-the-improvement). A single held event can allow a distant pulse to count. Two people close together may collapse into one estimate. Movement by carts, shadows or moving blur regions can mimic a person. A count does not establish who moved, how many unique shoppers visited or how long they waited.

## Reproduce

Use a clean checkout, run `make setup` and download [Measurements.zip](https://github.com/MohamedHamdy28/cctv-people-counting-and-queue-analytics/releases/download/v1.3.0/Measurements.zip) into the project directory.

```sh
unzip -jn Measurements.zip 'detections/*.json' -d outputs
make evaluate-lane
git diff --exit-code -- results/guard results/lane web/sample
```

The first stage reruns Guard and Crowd on all 15 earlier recordings. The second runs Guard and lane assist on a left and right aisle from the existing housewares recording and on one additional elevated storefront. It also runs Guard on the vertical sidewalk line. The two storefront lines share one clip. The two housewares lines use one clip and the same set of six references split by position. Neither comparison adds independent observations. This command regenerates the public results, leaving restricted aggregates and live traces untouched.

To run fresh YOLOX-M inference, check [model rights](../NOTICES.md), run `make crowd-model`, then run `make evaluate-lane` in a checkout without caches. For one real annotated MP4 use `make analyze INPUT=fixtures/forecourt.mp4 CONFIG=configs/forecourt.json`. For an aggregate comparison without writing a video, use the following command with matching geometry and a reference count for every whole second.

```sh
.venv/bin/python -m storeflow.verify_recording fixtures/forecourt.mp4 \
  --config configs/forecourt.json --reference fixtures/forecourt.json
```

## Sources

- [USDA, Miracles From Agriculture](recordings.md#forecourt-and-pavement), 1960, elevated exterior with carts, 652–662 s. Masked and silent. A passing car hides the feet of two pedestrians. The person at the doorway is already there at the start. No earlier position is visible. The other public control uses the elevated Intel housewares camera. See [recording credits](recordings.md).
- [Rahul son Boro, Uncut Retail Surveillance Videos](https://www.kaggle.com/datasets/rahulsonboro/uncut-retail-surveillance-videos), version 1. See [original calibration protocol](cctv.md). The busy D06 line runs from (0.77, 0.60) to (0.52, 0.60). Both D06 and D23 use height 0.33. D06 parts 76–85 form the development recording. Parts 86–91 are the following minute. We sampled every fifth frame at 960 × 540 and 4 Hz, checked source hashes and rejoined detections by timestamp. We decoded the pre-mask comparison in memory and kept only numeric evidence for scoring. Resampling and compression also differ between variants. The busy privacy derivative uses hand-positioned moving blur, which can encode movement by itself.
- [NSF Science Nation, VideoMining footage](https://archive.org/details/ScienceNationScienceOfShopping-CamerasAndSoftwareThatTrackOur), excerpts beginning at 52.0 and 64.8 s. Two shots from one overhead fisheye aisle camera span 64 and 34 frames at 10 fps. We masked the surrounding traffic, reduced the image to 480 × 270 and enlarged to 960 × 540. The gate spans x 336–436 at y 98 in the original 640 × 360 frame. Screen-down is inward and height is 0.15. Visual labels use walking centers, excluding passengers, cart fronts and incomplete approaches. The presentation speed is unknown. This tests a difficult camera angle only.
- Only aggregates from the last two sources are distributed. No footage, original frame samples, coordinates of tracked individuals, per-event labels or detections from those sources are in the release. Their results cannot be reproduced from the public download alone. All visual reference labels are AI-assisted and lack independent human verification.
