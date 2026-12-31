# Rights and dependencies

Copyright © 2026 MohamedHamdy28. All rights reserved in original code, UI, graphics and documentation. Publication allows inspection under the hosting platform’s terms. No separate license to redistribute, resell or deploy this project commercially is granted. Third-party terms remain with their owners.

## Inference artifacts

The [Megvii YOLOX repository](https://github.com/Megvii-BaseDetection/YOLOX) publishes its [source under Apache 2.0](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/LICENSE). This project uses an independent ONNX adapter, box decoding, association and counting implementation. It does not vendor YOLOX source, ByteTrack, Ultralytics code or model binaries.

The separately downloaded [YOLOX-Tiny ONNX model](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx) comes from the [0.1.1rc0 release](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0). The recorded SHA-256 is `427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7`. This is a digest of the file tested here, not an upstream signature. Fixed input is 416 × 416 BGR with top-left placement, 114 padding and no mean normalization. The adapter retains COCO class 0.

The optional recorded crowd profile uses [YOLOX-M ONNX](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_m.onnx) from the same publisher and release. Its 101,259,744 bytes have SHA-256 `21ff6cfdeb53b013bac2249599e55f00bff3cfdfdab37ed7a4620818c1d15b3f`. The adapter uses a 640 × 640 BGR input, conditional exposure lift and a person suppression threshold of 0.60. The same rights caveats below apply to both downloads.

A [maintainer discussed Apache 2.0 for a backbone package](https://github.com/Megvii-BaseDetection/YOLOX/issues/478). No separate, explicit license statement for this exact pretrained ONNX asset or a downstream commercial grant was located in the release or file metadata. The source license alone does not establish all weight or training-data rights. Review those rights with the publisher before commercial use or redistribution, or connect a detector licensed for your use. Download only if permitted. The replay requires no weights.

## Included assets and external tools

- See [footage provenance](docs/footage.md) and [recording credits](web/CREDITS.txt). Elekes Andor filmed Art Market Budapest 2024 (1) and (5). Krisztina Kónya, Ann Katrin Boomers and Anna Sieben supplied the Bochum waiting study via the Pedestrian Dynamics Data Archive. These third-party works remain under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include cropping, muting, privacy filtering, sampling and overlays. Reuse requires attribution. No image releases are implied.
- [Manrope](web/fonts/SOURCE.md) ships unmodified with its [SIL Open Font License 1.1 and copyright notice](web/fonts/OFL.txt). Interface icons and mark are drawn here.
- The application imports separately installed dependencies pinned in [requirements.txt](requirements.txt). ONNX Runtime, FastAPI, Pydantic and PyAV use MIT terms, NumPy, SciPy and Uvicorn use BSD terms, Pillow uses the HPND-style PIL license. OpenCV uses Apache 2.0, with separate terms for Python packaging and linked libraries. Pytest and HTTPX are test tools. psutil uses BSD terms. Consult each wheel’s notices for transitive components including linked codecs.
- [MediaMTX](https://github.com/bluenviron/mediamtx/blob/v1.15.6/LICENSE) is MIT and downloaded separately for loopback simulation. The simulator and media build invoke independently installed FFmpeg and ffprobe. [FFmpeg licensing](https://ffmpeg.org/legal.html) depends on the build, including GPL configurations with libx264. No encoder, native library, Docker image or broker is redistributed here. Review codec and H.264 obligations before packaging your own build. Browser checks and PDF printing use Playwright (Apache 2.0) and a locally installed Chromium browser.

### Supermarket recordings

The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.

[Supermarket sources, credits and changes](docs/supermarkets.md) cover McChord, March ARB, Kirtland, Camp Humphreys, Camp Pendleton and two archival USDA excerpts. DVIDS and the archive designate these works as public domain. Follow the linked usage conditions, preserve the notices, and review applicable privacy, trademark and likeness rights separately.

The [archival doorway](docs/recordings.md#forecourt-and-pavement) uses a third shot from the USDA film *Miracles From Agriculture* (1960), archived by Prelinger. The archive marks it public domain. We trimmed, cropped, muted, resampled, masked and annotated the shot. [Other evaluation material](docs/lane.md#sources) contributes aggregate measurements only.

### Longer public recordings

[Recording details and modifications](docs/recordings.md) cover the muted, masked adaptations of Barbara Rezar Grilc’s [Shopping carts](https://commons.wikimedia.org/wiki/Special:Redirect/page/75045011) for Sounds of Changes ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)) and Intel IoT Dev Kit / Cheston Contaoi's [store aisle](https://github.com/intel-iot-devkit/sample-videos/blob/7e3b6af86fe14634c6731d945d93c191d6ddedfc/store-aisle-detection.mp4) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Credit the original creators and indicate changes, including sampling, redaction, cropping and annotation. No endorsement or separate rights to likenesses or marks are implied.

### Evaluation-only CCTV

[Additional fixed-camera checks](docs/cctv.md) credit the sources of three aggregate evaluations. No footage, stills, per-frame observations or detection caches from these three checks are included.
