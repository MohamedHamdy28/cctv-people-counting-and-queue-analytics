# Does the time of confirmation matter?

The primary benchmark scores when each count is confirmed. This secondary diagnostic checks the same predictions at estimated line time. It was added after inspecting late confirmations. It cannot validate a change in counting accuracy. Neither totals nor decisions change.

Both profiles share the same track histories. For each crossing use the last pair of observed anchors bracketing the centerline in the correct direction before confirmation. Interpolate linearly between their presentation times when that segment intersects the finite gate. Use the original confirmation time for missing brackets. A held event never contributes to the Guard score. Same direction, one-to-one, within one second as before.

|Scene|Profile|Confirmed matches / extra|Estimated matches / extra|Missed at estimate|Fallbacks|
|---|---|---:|---:|---:|---:|
|carts|crowd|4 / 4|6 / 2|2|0|
|carts|guard|3 / 3|5 / 1|3|0|
|high|crowd|4 / 7|4 / 7|2|0|
|high|guard|3 / 3|3 / 3|3|0|
|door|crowd|7 / 1|7 / 1|1|0|
|door|guard|7 / 1|7 / 1|1|0|
|queue|crowd|9 / 0|9 / 0|1|0|
|queue|guard|9 / 0|9 / 0|1|0|
|normal|crowd|4 / 0|4 / 0|0|1|
|normal|guard|3 / 0|3 / 0|1|1|
|dim|crowd|4 / 0|4 / 0|3|0|
|dim|guard|4 / 0|4 / 0|3|0|
|stress|crowd|8 / 3|8 / 3|1|0|
|stress|guard|8 / 1|8 / 1|1|0|
|later|crowd|4 / 0|4 / 0|1|0|
|later|guard|4 / 0|4 / 0|1|0|
|entrance|crowd|3 / 10|3 / 10|1|0|
|entrance|guard|2 / 0|2 / 0|2|0|
|entrance2|crowd|1 / 0|1 / 0|0|0|
|entrance2|guard|1 / 0|1 / 0|0|0|
|exit|crowd|2 / 0|2 / 0|1|0|
|exit|guard|2 / 0|2 / 0|1|0|
|checkout|crowd|0 / 0|0 / 0|0|0|
|checkout|guard|0 / 0|0 / 0|0|0|
|lane|crowd|2 / 0|2 / 0|0|0|
|lane|guard|2 / 0|2 / 0|0|0|
|lobby|crowd|1 / 0|1 / 0|0|0|
|lobby|guard|1 / 0|1 / 0|0|0|
|register|crowd|0 / 0|0 / 0|0|0|
|register|guard|0 / 0|0 / 0|0|0|
