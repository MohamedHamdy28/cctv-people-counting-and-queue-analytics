# Which passages can the operator trust?

Crowd is the v1.1 reference. Guard reviews line events using the same boxes and timestamps. A held proposal stays in the evidence log and contributes no crossing. Missed passages still count against recall. All references are AI-assisted. The first two recordings are new checks. Each measures a different setting. [Protocol and limitations](../../docs/guard.md) · [Source credits](../../docs/recordings.md) · [Additional CCTV checks](../../docs/cctv.md)

![Extra events and missed passages](crossings.svg)

|View or repeat set|Profile|Ref in/out|Pred in/out|Abs error in/out|Match|Miss|Dup|Other extra|Held|Precision|Recall|F1|
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|[carts](carts-crowd.json)|crowd|8/0|7/1|1/1|4|4|1|3|0|0.500|0.500|0.500|
|[carts](carts-guard.json)|guard|8/0|6/0|2/0|3|5|1|2|2|0.500|0.375|0.429|
|[high](high-crowd.json)|crowd|6/0|10/1|4/1|4|2|0|7|0|0.364|0.667|0.471|
|[high](high-guard.json)|guard|6/0|6/0|0/0|3|3|0|3|5|0.500|0.500|0.500|
|all-doorways|crowd|5/4|10/7|5/5|7|2|2|8|0|0.412|0.778|0.538|
|all-doorways|guard|5/4|3/3|2/1|6|3|0|0|11|1.000|0.667|0.800|
|all-checkouts|crowd|1/1|1/1|0/0|2|0|0|0|0|1.000|1.000|1.000|
|all-checkouts|guard|1/1|1/1|0/0|2|0|0|0|0|1.000|1.000|1.000|
|regression|crowd|16/4|15/4|3/2|16|4|2|1|0|0.842|0.800|0.821|
|regression|guard|16/4|13/3|3/1|15|5|1|0|3|0.938|0.750|0.833|
|development|crowd|16/2|14/3|2/1|16|2|1|0|0|0.941|0.889|0.914|
|development|guard|16/2|14/3|2/1|16|2|1|0|0|0.941|0.889|0.914|
|[door](door-crowd.json)|crowd|6/2|5/3|1/1|7|1|1|0|0|0.875|0.875|0.875|
|[door](door-guard.json)|guard|6/2|5/3|1/1|7|1|1|0|0|0.875|0.875|0.875|
|[queue](queue-crowd.json)|crowd|10/0|9/0|1/0|9|1|0|0|0|1.000|0.900|0.947|
|[queue](queue-guard.json)|guard|10/0|9/0|1/0|9|1|0|0|0|1.000|0.900|0.947|
|[normal](normal-crowd.json)|crowd|4/0|4/0|0/0|4|0|0|0|0|1.000|1.000|1.000|
|[normal](normal-guard.json)|guard|4/0|3/0|1/0|3|1|0|0|1|1.000|0.750|0.857|
|[dim](dim-crowd.json)|crowd|3/4|1/3|2/1|4|3|0|0|0|1.000|0.571|0.727|
|[dim](dim-guard.json)|guard|3/4|1/3|2/1|4|3|0|0|0|1.000|0.571|0.727|
|[stress](stress-crowd.json)|crowd|9/0|10/1|1/1|8|1|2|1|0|0.727|0.889|0.800|
|[stress](stress-guard.json)|guard|9/0|9/0|0/0|8|1|1|0|2|0.889|0.889|0.889|
|[later](later-crowd.json)|crowd|1/4|0/4|1/0|4|1|0|0|0|1.000|0.800|0.889|
|[later](later-guard.json)|guard|1/4|0/4|1/0|4|1|0|0|0|1.000|0.800|0.889|
|[entrance](entrance-crowd.json)|crowd|4/0|9/4|5/4|3|1|2|8|0|0.231|0.750|0.353|
|[entrance](entrance-guard.json)|guard|4/0|2/0|2/0|2|2|0|0|11|1.000|0.500|0.667|
|[entrance2](entrance2-crowd.json)|crowd|1/0|1/0|0/0|1|0|0|0|0|1.000|1.000|1.000|
|[entrance2](entrance2-guard.json)|guard|1/0|1/0|0/0|1|0|0|0|0|1.000|1.000|1.000|
|[exit](exit-crowd.json)|crowd|0/3|0/2|0/1|2|1|0|0|0|1.000|0.667|0.800|
|[exit](exit-guard.json)|guard|0/3|0/2|0/1|2|1|0|0|0|1.000|0.667|0.800|
|[checkout](checkout-crowd.json)|crowd|0/0|0/0|0/0|0|0|0|0|0|—|—|—|
|[checkout](checkout-guard.json)|guard|0/0|0/0|0/0|0|0|0|0|0|—|—|—|
|[lane](lane-crowd.json)|crowd|1/1|1/1|0/0|2|0|0|0|0|1.000|1.000|1.000|
|[lane](lane-guard.json)|guard|1/1|1/1|0/0|2|0|0|0|0|1.000|1.000|1.000|
|[lobby](lobby-crowd.json)|crowd|0/1|0/1|0/0|1|0|0|0|0|1.000|1.000|1.000|
|[lobby](lobby-guard.json)|guard|0/1|0/1|0/0|1|0|0|0|0|1.000|1.000|1.000|
|[register](register-crowd.json)|crowd|0/0|0/0|0/0|0|0|0|0|0|—|—|—|
|[register](register-guard.json)|guard|0/0|0/0|0/0|0|0|0|0|0|—|—|—|

## Zone samples and alerts

Both profiles use identical tracks for zone measurements. Peaks show people at seconds. Blank comparisons are undefined. The checkout set includes startup and people being served. Door and aisle zones measure presence only.

|View or set|Seconds sampled|MAE|Ref peak|Pred peak|Timing error (s)|Alerts ref/pred|False/missed|Seen/gap (s)|
|---|---:|---:|---|---|---:|---:|---:|---:|
|carts|62|0.306|3 @ 2|4 @ 3.333333|1.333|0/1|1/0|61.8/0.0|
|high|65|0.277|3 @ 38|4 @ 46.6|8.600|3/3|1/1|64.8/0.0|
|all-doorways|32|0.438|—|—|—|1/0|0/1|31.6/0.0|
|all-checkouts|18|1.333|—|—|—|2/2|1/1|17.7/0.0|
|regression|75|0.493|—|—|—|2/2|1/1|74.7/0.0|
|development|58|0.276|—|—|—|1/1|0/0|57.8/0.0|
|door|30|0.200|3 @ 22|3 @ 21.6|0.400|0/0|0/0|29.9/0.0|
|queue|28|0.357|10 @ 23|10 @ 23.0|0.000|1/1|0/0|27.9/0.0|
|normal|27|0.185|2 @ 7|3 @ 26.1|19.100|0/0|0/0|26.9/0.0|
|dim|28|0.500|3 @ 7|4 @ 10.4|3.400|1/1|1/1|27.9/0.0|
|stress|20|0.900|5 @ 0|8 @ 4.8|4.800|1/1|0/0|19.9/0.0|
|later|54|0.315|2 @ 13|3 @ 28.9|15.900|0/1|1/0|53.9/0.0|
|entrance|10|1.200|3 @ 3|3 @ 9.3|6.300|1/0|0/1|9.9/0.0|
|entrance2|5|0.000|1 @ 3|1 @ 2.9|0.100|0/0|0/0|4.9/0.0|
|exit|4|0.500|2 @ 0|3 @ 3.1|3.100|0/0|0/0|3.9/0.0|
|checkout|4|1.750|5 @ 0|6 @ 0.9|0.900|1/1|0/0|3.9/0.0|
|lane|12|0.833|3 @ 0|3 @ 0.8|0.800|1/1|1/1|11.9/0.0|
|lobby|13|0.000|1 @ 9|1 @ 8.9|0.100|0/0|0/0|12.9/0.0|
|register|2|3.500|4 @ 0|1 @ 0.4|0.400|0/0|0/0|1.9/0.0|

## Fresh offline inference on the new recordings

YOLOX-M on one ONNX Runtime CPU thread per job. Decode + detect FPS includes RSS sampling, excludes model loading, association, verification, delivery and export. Detection latency includes pre/postprocessing. No warm-up or frame skipping. Shared host under variable load.

|Recording|Frames|Input FPS|Decode + detect FPS|Detection p50/p95 ms|Peak RSS MiB|CPU|
|---|---:|---:|---:|---:|---:|---|
|carts|372|6|2.82|351.5/363.3|513.2|AMD EPYC 9V45 96-Core Processor|
|high|325|5|3.06|319.2/341.1|517.9|AMD EPYC 9V45 96-Core Processor|
