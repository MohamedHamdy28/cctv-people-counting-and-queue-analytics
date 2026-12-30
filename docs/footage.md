# Footage and reference labels

All five MP4s are original 3D renders of a fictional shop. No person, real camera feed, photograph, motion capture, stock mesh or third-party video appears in them. The footage tests counting logic, tracking and delivery on predictable inputs. It cannot establish accuracy on a real shop floor.

## What each camera sees

Every clip has a fixed elevated camera, 200 frames at 10 frames/s, 960 × 540 pixels, H.264 / YUV 4:2:0 and no audio. The lower-left label identifies synthetic footage. The clips have different paths, viewpoints or lighting and share a renderer and character designs. The three held-out sequences are separate recordings of synthetic scenarios, so the 600 zone observations are strongly correlated.

| Split | File | What to review |
|---|---|---|
| Development | [Door](../web/sample/door.mp4) | A pause at the threshold, opposite-direction overlap and a U-turn. Four entries and two exits. |
| Development | [Checkout](../web/sample/queue.mp4) | Five customers approach the counter, queue, then leave toward the foreground. |
| Held out | [Normal](../fixtures/normal.mp4) | Eight crossings from an oblique camera with separated passages. |
| Held out | [Stress](../fixtures/stress.mp4) | Ten crossings, including a three-way overlap and a pause just beyond the line. |
| Held out | [Dim](../fixtures/dim.mp4) | Eight crossings under simulated low light. The shader scales the RGB output to 32%. This does not simulate infrared, sensor noise or auto-exposure. |

The checkout camera measures presence in front of the counter. The other four zones measure presence just inside the entrance. These zones exercise the same polygon rule. The held-out zone counts do **not** validate a service queue or predict waiting times. At checkout the optional line measures movement through the lane. Only the doorway line corresponds to entering or leaving the shop. Totals across views do not represent distinct visitors.

## How the references were made

[Scene generator](../scripts/scenes.py) builds the room and articulated figures from geometric primitives. It projects each shopper’s floor position through a perspective camera. The render uses a fixed seed, joint motion driven by walking distance, lighting, shadows and four-sample antialiasing. FFmpeg encodes the rendered RGB frames without audio or inherited source metadata.

The [editable reference files](../fixtures) use clip seconds and normalized image coordinates with origin at top left. The segment runs from the near to the far side of the threshold. Positive cross product corresponds to entry. Each crossing time comes from linear interpolation of a shopper’s floor path through the finite segment. Each queue label comes from a point-in-rectangle test in world space every 0.1 s. The four projected corners form the on-screen polygon. These labels use the ground point under the body, even during occlusion. The bottom of a detected bounding box can differ by a step or more.

Only the camera geometry configures the analytics. Target counts and crossing labels are evaluation inputs. There are no identity annotations, biometric features or ID-switch scores.

## Independent visual spot check

An AI assistant read the encoded development frames with just the polygon, line and time overlaid. It visually estimated the midpoint near the feet, without predicted boxes, tracks or totals. These observations are **AI-assisted**, with no human review. They are recorded separately in [audit.json](../fixtures/audit.json). The observer had also worked on the scene design, so this is a sanity check with known context. The held-out benchmark uses renderer labels only.

| Clip | Sample times in seconds | Observed people in polygon |
|---|---|---|
| Door | 1.2, 4.5, 6.7, 7.7, 10.3, 12.0, 14.8, 17.4 | 0, 2, 0, 1, 0, 1, 0, 1 |
| Checkout | 1.2, 3.3, 5.4, 6.9, 8.6, 11.0, 14.8, 18.8 | 0, 1, 2, 3, 4, 5, 3, 0 |

At the door, the orange shopper is still left of the line at 5.5 s. At 6.7 s the blue shopper blocks part of the orange shopper. By 7.7 s they have traded sides, supporting one passage each way. In the same footage, the right polygon boundary passes near moving feet at 4.5 and 12.0 s. At 12.0 s the visual check counted one inside, while the renderer placed two inside. The other 15 spot checks agreed with the renderer. A real pilot should review boundary cases with the operator and move the polygon clear of through traffic where possible.

Use the application environment to recreate the contact sheets without a model. Edit the times and counts in a copy of the audit file to repeat the check. Preserve the published references when reproducing the benchmark.

```sh
.venv/bin/python scripts/scenes_audit.py
# outputs/door-review.jpg and outputs/queue-review.jpg
```

## Optional regeneration

The MP4s and labels are already included. For independent regeneration, use a separate working copy because these commands replace the five clips and their reference files. The generator was run on Linux with Python 3.12, Mesa llvmpipe over EGL and FFmpeg with libx264. Graphics drivers and encoders can produce different pixels and hashes. Use the checked-in MP4s for comparison with the published numbers.

```sh
python3.12 -m venv .venv-scenes
.venv-scenes/bin/python -m pip install moderngl==5.12.0 glcontext==3.3.0 numpy==2.2.6 Pillow==12.0.0
.venv-scenes/bin/python scripts/scenes.py door queue normal stress dim
```

## Source and rights review

- [MOT17](https://motchallenge.net/data/MOT17/) specifies [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). Its noncommercial condition is unsuitable for this portfolio. No benchmark footage from that source is included.
- Searches for [retail CCTV](https://www.pexels.com/search/videos/retail%20cctv/) and [checkout queues](https://www.pexels.com/search/videos/checkout%20queue/) were considered under the [Pexels license](https://www.pexels.com/license/) and [terms](https://www.pexels.com/terms-of-service/). General permission to modify footage does not establish consent for this analytics demonstration and distribution of reusable inference inputs. No stock footage was selected.
- The synthetic label uses Pillow’s embedded subset of [Aileron Regular](https://dotcolon.net/font/aileron/) by dot colon, released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Only rasterized text appears. No font, graphics runtime, FFmpeg binary or other third-party component is distributed with the clips.
- The original scenes and clips are part of this project. Public viewing does not grant a separate license to repackage or sell the footage.
