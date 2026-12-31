# How well do elevated cameras capture crossings?

[New lane-assist test and sensitivity to privacy masks](lane.md) · [v1.3 results](../results/lane/README.md)

**The busier grocery aisle missed all six passages with Guard.** The two-minute aisle with clearer movement matched both. Anyone considering this camera position should review missed visits before relying on a low false count. These two fixed cameras show grocery shelves and hand baskets. The source describes a commercial mall. The store format is unverified. Neither aisle shows wheeled carts crossing a supermarket door.

[Aggregate data](../results/guard/local.json) · [Publicly reproducible benchmarks](../results/guard/README.md) · [Camera setup and verification](guard.md#reproduce)

## Sight lines and counts

The same detector output feeds both decisions. An event matches once, with the right direction and confirmation within one second of the visual estimate. Extra includes duplicates. Held proposals remain reviewable and contribute no automatic count. The reference still counts toward misses. Counts refer to passages, so a return trip can count twice.

| View | Rule | Seconds | Ref in/out | Predicted in/out | Matched | Missed | Extra | Held | Unsupported windows |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Quieter aisle | Crowd | 120 | 1/1 | 1/1 | 2 | 0 | 0 | 0 | 0 |
| Quieter aisle | Guard | 120 | 1/1 | 1/1 | 2 | 0 | 0 | 0 | 0 |
| Busier aisle | Crowd | 100 | 4/2 | 0/1 | 1 | 5 | 0 | 0 | 3 |
| Busier aisle | Guard | 100 | 4/2 | 0/0 | 0 | 6 | 0 | 1 | 3 |
| Homecare store | Crowd | 111 | 6/4 | 10/11 | 6 | 4 | 15 | 0 | 0 |
| Homecare store | Guard | 111 | 6/4 | 6/4 | 5 | 5 | 5 | 11 | 0 |

Three of the six busier-aisle labels lack even a pair of detections on opposite sides in the right order. The tracker proposed just one crossing. It was a valid exit. Guard withheld it because the lower edge of the box moved abruptly. Guard cannot recover events that were never proposed. Automatic counting is unsuitable at that gate with these settings.

**Matching totals can conceal errors.** At the homecare store, Guard reported exactly six entries and four exits, the same totals as the reference. Only five of the ten events matched in direction and time. Eleven proposals were held. The checkout zone missed both alerts and underestimated the peak by five people. Neither output is ready for staffing decisions.

**Unsupported windows** is a diagnostic added after the experiment. For each reference, inspect one second before and after its estimated time. Keep raw person anchors inside the line's projected span, beyond the dead band, with score at least 0.08. Look for an approach-side observation followed by a departure-side observation in a later frame. If none exist, flag that window. The check ignores identity and confidence beyond the low cutoff. Unrelated people can satisfy it. It neither changes the score nor establishes an upper bound on recall. See [the local verification command](../storeflow/verify_recording.py).

## Presence in the marked area

The zone outputs are identical across both rules. Each second contributes one sample starting at zero. Mean absolute error (MAE) is measured in people. Alerts require three or more people for two seconds. A small error in a mostly empty zone can coexist with poor passage counts.

| View | Samples | MAE | Peak predicted/reference | Alerts predicted/reference | False alerts | Missed alerts |
|---|---:|---:|---:|---:|---:|---:|
| Quieter aisle | 120 | 0.017 | 1/1 | 0/0 | 0 | 0 |
| Busier aisle | 100 | 0.160 | 1/1 | 0/0 | 0 | 0 |
| Homecare store | 111 | 4.568 | 2/7 | 0/2 | 0 | 2 |

The grocery polygons cover parts of aisles. The third polygon covers the customer side of a checkout, including passersby. No estimate distinguishes a shopper waiting to pay from someone crossing the area.

## What was measured

These are separate tests from the [Ljubljana supermarket gate and elevated housewares view](recordings.md). The gate has carts but a camera near customer height. The housewares aisle tests a higher viewpoint. None of these recordings independently validates a long, crowded, elevated supermarket doorway with carts.

- **Grocery aisles.** Rahul son Boro, [Uncut Retail Surveillance Videos](https://www.kaggle.com/datasets/rahulsonboro/uncut-retail-surveillance-videos), Kaggle version 1. The ordinary shopping portions span twelve consecutive ten-second segments from camera D23 (parts 1–12) and ten from D06 (parts 76–85). The latter was selected for activity. Joins appeared continuous on inspection. The original camera clock was unavailable. One frame in five was retained from 20 fps, yielding 480 and 400 frames. Inward motion points toward the far end of the aisle.
- **High street homecare retailer.** HDCCTV Cameras, [iProx retail installation](https://commons.wikimedia.org/wiki/Special:Redirect/page/198648192). The camera looks down at a checkout and entrance mat. The source identifies a homecare shop. A diagonal line across the mat counts movement toward the upper left as inward. Returning from the basket area can cross this boundary. Bottom cropping hides feet. Sampling the 110.95-second original yielded 444 frames over 111 seconds. About three seconds at the beginning and thirteen at the end are nearly static and remain in the sample.
- **Protocol.** Each camera used a silent, privacy-masked 960 × 540 derivative at 4 fps. Masking, downsampling and occlusion may remove useful evidence. An AI assistant estimated foot locations, times and zone counts from the recordings before scoring. No independent human adjudication was available. Both passes use the same calibration and YOLOX-M boxes with ONNX Runtime on an AMD EPYC 9V74 CPU. Aisle detection was split across workers and reassembled by timestamp before tracking. No worker restart or source segment reset a track.
- **Distribution.** The Kaggle description invites tracking tests but gives no clear promotional redistribution grant. Commons lists the automated capture as public domain with a jurisdictional caveat. Only aggregate metrics are included here. The release omits these recordings, frames, labels and detections. Independent rescoring of these three specific runs from the download alone is unavailable. The public comparison includes 15 other recordings with labels and detection caches.

The single-worker homecare pass processed 444 frames in 1,052.84 seconds (0.42 fps for decoding and detection). Detection latency was 2.02 s at the median and 4.53 s at the 95th percentile. Peak process memory was 501 MiB. These are measurements on a shared four-vCPU host with competing jobs. They are separate from the [two faster public camera measurements](../results/guard/README.md#fresh-offline-inference-on-the-new-recordings).

## Before using this angle

Place the gate where both sides of the floor remain visible during peak traffic. Mark a separate evaluation interval before adjusting the camera. Compare with a human tally that includes carts, side-by-side arrivals and returns. Report missed passages alongside false counts. When several labels lack raw support, check visibility and detector coverage before changing the crossing rule.
