# Where the recordings came from

The released clips are real camera recordings. The original two dashboard views show an indoor market passage and an outdoor waiting experiment. They were filmed at different venues. Neither view establishes purchases, a checkout service rate, individual wait times or an entire shop’s headcount.

See [supermarket recordings and credits](supermarkets.md) for the seven added shots, including the two additional dashboard cameras.

## Attribution and rights

- **Elekes Andor** filmed [Art Market Budapest 2024 (5)](https://commons.wikimedia.org/wiki/File:Art_Market_Budapest_2024_%285%29.ogg) and [Art Market Budapest 2024 (1)](https://commons.wikimedia.org/wiki/File:Art_Market_Budapest_2024_%281%29.ogg) on 20 October 2024. Both Commons file pages identify them as the contributor's own work under CC BY 4.0.
- **Krisztina Kónya, Ann Katrin Boomers and Anna Sieben** recorded [Waiting and walking with strangers](https://doi.org/10.34735/ped.2020.2) in Bochum in 2020. Forschungszentrum Jülich published the data in 2023. The [Pedestrian Dynamics Data Archive](https://ped.fz-juelich.de/da/doku.php?id=waiting_with_strangers) links to the overview recordings and states CC BY 4.0 unless specified otherwise. Its [registry entry](https://www.re3data.org/repository/r3d100013370) lists CC BY 4.0 under data licenses. The DOI metadata has no additional file-specific grant. These are real volunteers in a controlled waiting exercise.
- The underlying recordings remain under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). It allows copying and adaptation, including for commercial purposes, with attribution, a license reference and disclosure of changes. Preserve the source credits. No endorsement or individual likeness releases are implied. Copyright licensing does not establish compliance with local privacy law. Check applicable rights before reuse.

## Published excerpts

Source times are seconds from the beginning of the original file. Width, height, left and top are expressed in pixels before scaling. Each interval excludes its right endpoint. The two market passage windows and the dim exercise do not overlap.

| File | Source | Interval | Crop | Use |
|---|---|---|---|---|
| [door](../web/sample/door.mp4) | Market 5 | 0–30 | 1120 × 630 at 114, 402 | Development. The arrow points right past the sign. Two visitors overlap, and a passerby pauses nearby. |
| [queue](../web/sample/queue.mp4) | Bochum 1 | 39–67 | 2304 × 1296 at 260, 288 | Development. A group approaches the taped waiting area and stops. |
| [normal](../fixtures/normal.mp4) | Market 1 | 64–91 | 960 × 540 at 96, 180 | Test. Partial occlusions between booths, visitors standing near the line. |
| [dim](../fixtures/dim.mp4) | Market 5 | 84–112 | 1120 × 630 at 114, 402 | Test. A different line and **simulated low light** applied to a real recording. |
| [stress](../fixtures/stress.mp4) | Bochum 1 | 387–407 | 2304 × 1296 at 260, 288 | Test. A cluster leaves the marked area together. The arrow points away from the camera. |
| [later](../fixtures/later.mp4) | Market 5 | 30–84 | 1120 × 630 at 114, 402 | Separate time-window check using the original market calibration unchanged. |

### Source fingerprints

- [Market 5](https://upload.wikimedia.org/wikipedia/commons/a/a8/Art_Market_Budapest_2024_%285%29.ogg) SHA-256 `2e40ddbea573ac98f3db1fe416dd026016182fe2b3053162a916dc0cb1722e11`
- [Market 1](https://upload.wikimedia.org/wikipedia/commons/b/bf/Art_Market_Budapest_2024_%281%29.ogg) SHA-256 `86cba326f72bc6b62cb5fdae4f7e212320662135f1d9e1e2085f0ca95bcc55e0`
- [Bochum archive](https://ped.fz-juelich.de/experiments/2020.10.14_Bochum_Uni_Social/data/GoPro_Videos.zip) member `1.mp4` SHA-256 `0a81a7dfacb4e9f657dcd3c4e7c71d106463aab29c9fed65fbe923cf759f3f66`

## What changed

The evaluation starts from the masked files in this repository. No original download is necessary. Each result JSON pins its exact input by SHA-256. The recording excerpts were cropped, sampled at 10 frames/s, scaled to 960 × 540, stripped of audio and source metadata and encoded as H.264, YUV 4:2:0. Preprocessing smoothed the image and blurred upper portions of detected person boxes over adjacent frames before the evaluation pass. No face recognition or sensitive attributes were used.

The three test excerpts have stronger filtering, with a wider mask, two frames of temporal expansion on each side and Gaussian smoothing at 1.65 px. The two demo clips and the later check use a tighter mask with one neighboring frame on either side and smoothing at 0.85 px. The dim excerpt additionally multiplies the color channels by 0.40. It cannot establish night, IR or sensor performance. Filtering can weaken detections and sometimes blurs objects. Viewpoint, motion, lighting, masking and line placement vary together across the test clips. Their effects cannot be separated here.

The detector runs anew on the released pixels. Reference annotations and preprocessing boxes are never fed to the tracker. The dashboard, reports, annotated derivatives and silent overview use those results. The network drill stretches the two examples for forward-only loopback playback. No recording of an external stream is included.

## How to audit the labels

The [JSON files](../fixtures) contain **AI-assisted visual readings**, without independent human adjudication. An AI reviewer examined the corresponding unannotated source frames, checked neighboring times around crossings and sampled zone presence at every whole second. A separate AI review pass covered the three test clips and the later interval without seeing model results. The development geometry went through several iterations. These labels are estimates, especially where two people overlap or feet fall close to a boundary. The [report checks](../fixtures/audit.json) are a subset of those observations.

Count the midpoint between the feet, estimating through short occlusions from neighboring frames. Label sustained passages through the finite segment in seconds. Moving to the positive cross-product side is entry. A zone count includes people standing or passing through. Positions are normalized from the top left. Inspect the overlapping market pair near 3.6 s, the partially hidden visitors at 3–7 s in normal and the group near 9 s in dim. In later, the visitor near 26.6 s briefly straddles the segment. Two walkers at 37.9 and 44.1 s appear to pass just below the endpoint and were excluded. A few pixels of uncertainty could change both decisions. Edit references independently of model output, keep the matching geometry, then run `make evaluate`. For private inputs use the [operator review workflow](setup.md#check-counts-independently).
