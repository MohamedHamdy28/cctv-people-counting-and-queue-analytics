# Recorded crowd benchmark

See the [method and limits](../../docs/crowd.md) and [supermarket sources](../../docs/supermarkets.md). Each clip has five runs. Legacy reproduces v1.0 at IoU 0.30. Tracker switches association and clipped-edge handling only. Detail switches to the entire high-resolution detector path only. Crowd uses both. Steady adds a persistence rule. References are AI-assisted visual estimates.

Doorways and checkouts form the first supermarket split. The final check contains two additional recordings, excluded from those totals. The three rows starting with all- include that final pair for descriptive totals. Checkout crossings are movements across the aisle or boundary, separate from zone presence. All scores include startup. Dashes mark undefined values.

![Matches out of twenty and extra predictions](crowd.svg)

## Directional events

|Set or camera|Profile|Ref in/out|Pred in/out|Abs error in/out|TP|Miss|Dup|Other FP|Precision|Recall|F1|
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|final-check|legacy|0/1|0/0|0/1|0|1|0|0|—|0.000|0.000|
|final-check|tracker|0/1|0/1|0/0|1|0|0|0|1.000|1.000|1.000|
|final-check|detail|0/1|0/0|0/1|0|1|0|0|—|0.000|0.000|
|final-check|crowd|0/1|0/1|0/0|1|0|0|0|1.000|1.000|1.000|
|final-check|steady|0/1|0/0|0/1|0|1|0|0|—|0.000|0.000|
|development|legacy|16/2|14/3|2/1|16|2|0|1|0.941|0.889|0.914|
|development|tracker|16/2|16/4|0/2|18|0|0|2|0.900|1.000|0.947|
|development|detail|16/2|13/3|3/1|15|3|1|0|0.938|0.833|0.882|
|development|crowd|16/2|14/3|2/1|16|2|1|0|0.941|0.889|0.914|
|development|steady|16/2|14/2|2/0|16|2|0|0|1.000|0.889|0.941|
|regression|legacy|16/4|4/3|12/3|6|14|0|1|0.857|0.300|0.444|
|regression|tracker|16/4|7/5|9/3|9|11|0|3|0.750|0.450|0.562|
|regression|detail|16/4|15/2|5/2|15|5|1|1|0.882|0.750|0.811|
|regression|crowd|16/4|15/4|3/2|16|4|2|1|0.842|0.800|0.821|
|regression|steady|16/4|13/2|3/2|12|8|2|1|0.800|0.600|0.686|
|later-window|legacy|1/4|1/5|0/1|5|0|1|0|0.833|1.000|0.909|
|later-window|tracker|1/4|1/4|0/0|5|0|0|0|1.000|1.000|1.000|
|later-window|detail|1/4|1/3|0/1|4|1|0|0|1.000|0.800|0.889|
|later-window|crowd|1/4|0/4|1/0|4|1|0|0|1.000|0.800|0.889|
|later-window|steady|1/4|0/4|1/0|4|1|0|0|1.000|0.800|0.889|
|supermarkets|legacy|6/4|12/8|6/4|10|0|4|6|0.500|1.000|0.667|
|supermarkets|tracker|6/4|15/9|9/5|10|0|5|9|0.417|1.000|0.588|
|supermarkets|detail|6/4|10/3|4/3|7|3|1|5|0.538|0.700|0.609|
|supermarkets|crowd|6/4|11/7|5/5|8|2|2|8|0.444|0.800|0.571|
|supermarkets|steady|6/4|5/5|1/3|6|4|0|4|0.600|0.600|0.600|
|doorways|legacy|5/3|11/7|6/4|8|0|4|6|0.444|1.000|0.615|
|doorways|tracker|5/3|14/8|9/5|8|0|5|9|0.364|1.000|0.533|
|doorways|detail|5/3|9/2|4/3|5|3|1|5|0.455|0.625|0.526|
|doorways|crowd|5/3|10/6|5/5|6|2|2|8|0.375|0.750|0.500|
|doorways|steady|5/3|4/4|1/3|4|4|0|4|0.500|0.500|0.500|
|checkouts|legacy|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|checkouts|tracker|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|checkouts|detail|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|checkouts|crowd|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|checkouts|steady|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|all-doorways|legacy|5/4|11/7|6/5|8|1|4|6|0.444|0.889|0.593|
|all-doorways|tracker|5/4|14/9|9/5|9|0|5|9|0.391|1.000|0.562|
|all-doorways|detail|5/4|9/2|4/4|5|4|1|5|0.455|0.556|0.500|
|all-doorways|crowd|5/4|10/7|5/5|7|2|2|8|0.412|0.778|0.538|
|all-doorways|steady|5/4|4/4|1/4|4|5|0|4|0.500|0.444|0.471|
|all-checkouts|legacy|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|all-checkouts|tracker|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|all-checkouts|detail|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|all-checkouts|crowd|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|all-checkouts|steady|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|all-stores|legacy|6/5|12/8|6/5|10|1|4|6|0.500|0.909|0.645|
|all-stores|tracker|6/5|15/10|9/5|11|0|5|9|0.440|1.000|0.611|
|all-stores|detail|6/5|10/3|4/4|7|4|1|5|0.538|0.636|0.583|
|all-stores|crowd|6/5|11/8|5/5|9|2|2|8|0.474|0.818|0.600|
|all-stores|steady|6/5|5/5|1/4|6|5|0|4|0.600|0.545|0.571|
|[door](door-legacy.json)|legacy|6/2|6/2|0/0|8|0|0|0|1.000|1.000|1.000|
|[door](door-tracker.json)|tracker|6/2|6/2|0/0|8|0|0|0|1.000|1.000|1.000|
|[door](door-detail.json)|detail|6/2|5/3|1/1|7|1|1|0|0.875|0.875|0.875|
|[door](door-crowd.json)|crowd|6/2|5/3|1/1|7|1|1|0|0.875|0.875|0.875|
|[door](door-steady.json)|steady|6/2|5/2|1/0|7|1|0|0|1.000|0.875|0.933|
|[queue](queue-legacy.json)|legacy|10/0|8/1|2/1|8|2|0|1|0.889|0.800|0.842|
|[queue](queue-tracker.json)|tracker|10/0|10/2|0/2|10|0|0|2|0.833|1.000|0.909|
|[queue](queue-detail.json)|detail|10/0|8/0|2/0|8|2|0|0|1.000|0.800|0.889|
|[queue](queue-crowd.json)|crowd|10/0|9/0|1/0|9|1|0|0|1.000|0.900|0.947|
|[queue](queue-steady.json)|steady|10/0|9/0|1/0|9|1|0|0|1.000|0.900|0.947|
|[normal](normal-legacy.json)|legacy|4/0|0/0|4/0|0|4|0|0|—|0.000|0.000|
|[normal](normal-tracker.json)|tracker|4/0|2/1|2/1|1|3|0|2|0.333|0.250|0.286|
|[normal](normal-detail.json)|detail|4/0|3/0|1/0|3|1|0|0|1.000|0.750|0.857|
|[normal](normal-crowd.json)|crowd|4/0|4/0|0/0|4|0|0|0|1.000|1.000|1.000|
|[normal](normal-steady.json)|steady|4/0|4/0|0/0|3|1|0|1|0.750|0.750|0.750|
|[dim](dim-legacy.json)|legacy|3/4|0/2|3/2|2|5|0|0|1.000|0.286|0.444|
|[dim](dim-tracker.json)|tracker|3/4|1/3|2/1|4|3|0|0|1.000|0.571|0.727|
|[dim](dim-detail.json)|detail|3/4|1/2|2/2|3|4|0|0|1.000|0.429|0.600|
|[dim](dim-crowd.json)|crowd|3/4|1/3|2/1|4|3|0|0|1.000|0.571|0.727|
|[dim](dim-steady.json)|steady|3/4|1/2|2/2|3|4|0|0|1.000|0.429|0.600|
|[stress](stress-legacy.json)|legacy|9/0|4/1|5/1|4|5|0|1|0.800|0.444|0.571|
|[stress](stress-tracker.json)|tracker|9/0|4/1|5/1|4|5|0|1|0.800|0.444|0.571|
|[stress](stress-detail.json)|detail|9/0|11/0|2/0|9|0|1|1|0.818|1.000|0.900|
|[stress](stress-crowd.json)|crowd|9/0|10/1|1/1|8|1|2|1|0.727|0.889|0.800|
|[stress](stress-steady.json)|steady|9/0|8/0|1/0|6|3|2|0|0.750|0.667|0.706|
|[later](later-legacy.json)|legacy|1/4|1/5|0/1|5|0|1|0|0.833|1.000|0.909|
|[later](later-tracker.json)|tracker|1/4|1/4|0/0|5|0|0|0|1.000|1.000|1.000|
|[later](later-detail.json)|detail|1/4|1/3|0/1|4|1|0|0|1.000|0.800|0.889|
|[later](later-crowd.json)|crowd|1/4|0/4|1/0|4|1|0|0|1.000|0.800|0.889|
|[later](later-steady.json)|steady|1/4|0/4|1/0|4|1|0|0|1.000|0.800|0.889|
|[entrance](entrance-legacy.json)|legacy|4/0|10/4|6/4|4|0|4|6|0.286|1.000|0.444|
|[entrance](entrance-tracker.json)|tracker|4/0|13/5|9/5|4|0|5|9|0.222|1.000|0.364|
|[entrance](entrance-detail.json)|detail|4/0|7/1|3/1|3|1|1|4|0.375|0.750|0.500|
|[entrance](entrance-crowd.json)|crowd|4/0|9/4|5/4|3|1|2|8|0.231|0.750|0.353|
|[entrance](entrance-steady.json)|steady|4/0|3/2|1/2|1|3|0|4|0.200|0.250|0.222|
|[entrance2](entrance2-legacy.json)|legacy|1/0|1/0|0/0|1|0|0|0|1.000|1.000|1.000|
|[entrance2](entrance2-tracker.json)|tracker|1/0|1/0|0/0|1|0|0|0|1.000|1.000|1.000|
|[entrance2](entrance2-detail.json)|detail|1/0|1/0|0/0|1|0|0|0|1.000|1.000|1.000|
|[entrance2](entrance2-crowd.json)|crowd|1/0|1/0|0/0|1|0|0|0|1.000|1.000|1.000|
|[entrance2](entrance2-steady.json)|steady|1/0|1/0|0/0|1|0|0|0|1.000|1.000|1.000|
|[exit](exit-legacy.json)|legacy|0/3|0/3|0/0|3|0|0|0|1.000|1.000|1.000|
|[exit](exit-tracker.json)|tracker|0/3|0/3|0/0|3|0|0|0|1.000|1.000|1.000|
|[exit](exit-detail.json)|detail|0/3|1/1|1/2|1|2|0|1|0.500|0.333|0.400|
|[exit](exit-crowd.json)|crowd|0/3|0/2|0/1|2|1|0|0|1.000|0.667|0.800|
|[exit](exit-steady.json)|steady|0/3|0/2|0/1|2|1|0|0|1.000|0.667|0.800|
|[checkout](checkout-legacy.json)|legacy|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[checkout](checkout-tracker.json)|tracker|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[checkout](checkout-detail.json)|detail|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[checkout](checkout-crowd.json)|crowd|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[checkout](checkout-steady.json)|steady|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[lane](lane-legacy.json)|legacy|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|[lane](lane-tracker.json)|tracker|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|[lane](lane-detail.json)|detail|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|[lane](lane-crowd.json)|crowd|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|[lane](lane-steady.json)|steady|1/1|1/1|0/0|2|0|0|0|1.000|1.000|1.000|
|[lobby](lobby-legacy.json)|legacy|0/1|0/0|0/1|0|1|0|0|—|0.000|0.000|
|[lobby](lobby-tracker.json)|tracker|0/1|0/1|0/0|1|0|0|0|1.000|1.000|1.000|
|[lobby](lobby-detail.json)|detail|0/1|0/0|0/1|0|1|0|0|—|0.000|0.000|
|[lobby](lobby-crowd.json)|crowd|0/1|0/1|0/0|1|0|0|0|1.000|1.000|1.000|
|[lobby](lobby-steady.json)|steady|0/1|0/0|0/1|0|1|0|0|—|0.000|0.000|
|[register](register-legacy.json)|legacy|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[register](register-tracker.json)|tracker|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[register](register-detail.json)|detail|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[register](register-crowd.json)|crowd|0/0|0/0|0/0|0|0|0|0|—|—|—|
|[register](register-steady.json)|steady|0/0|0/0|0/0|0|0|0|0|—|—|—|

## Zone samples and alerts

Peak cells show first count at time in seconds. Sampled reference peaks can miss between-second changes. An alert more than one second late contributes both a missed reference and a false prediction.

|Set or camera|Profile|Samples|MAE|Ref peak|Measured peak|Timing error (s)|Alerts ref / pred|False / missed|Seen / gap (s)|
|---|---|---:|---:|---|---|---:|---|---|---|
|final-check|legacy|15|0.467|—|—|—|0 / 0|0 / 0|14.8 / 0.0|
|final-check|tracker|15|0.467|—|—|—|0 / 0|0 / 0|14.8 / 0.0|
|final-check|detail|15|0.467|—|—|—|0 / 0|0 / 0|14.8 / 0.0|
|final-check|crowd|15|0.467|—|—|—|0 / 0|0 / 0|14.8 / 0.0|
|final-check|steady|15|0.467|—|—|—|0 / 0|0 / 0|14.8 / 0.0|
|development|legacy|58|0.259|—|—|—|1 / 1|0 / 0|57.8 / 0.0|
|development|tracker|58|0.276|—|—|—|1 / 1|0 / 0|57.8 / 0.0|
|development|detail|58|0.293|—|—|—|1 / 1|0 / 0|57.8 / 0.0|
|development|crowd|58|0.276|—|—|—|1 / 1|0 / 0|57.8 / 0.0|
|development|steady|58|0.276|—|—|—|1 / 1|0 / 0|57.8 / 0.0|
|regression|legacy|75|0.400|—|—|—|2 / 1|0 / 1|74.7 / 0.0|
|regression|tracker|75|0.453|—|—|—|2 / 2|1 / 1|74.7 / 0.0|
|regression|detail|75|0.480|—|—|—|2 / 2|1 / 1|74.7 / 0.0|
|regression|crowd|75|0.493|—|—|—|2 / 2|1 / 1|74.7 / 0.0|
|regression|steady|75|0.493|—|—|—|2 / 2|1 / 1|74.7 / 0.0|
|later-window|legacy|54|0.278|—|—|—|0 / 1|1 / 0|53.9 / 0.0|
|later-window|tracker|54|0.278|—|—|—|0 / 1|1 / 0|53.9 / 0.0|
|later-window|detail|54|0.296|—|—|—|0 / 1|1 / 0|53.9 / 0.0|
|later-window|crowd|54|0.315|—|—|—|0 / 1|1 / 0|53.9 / 0.0|
|later-window|steady|54|0.315|—|—|—|0 / 1|1 / 0|53.9 / 0.0|
|supermarkets|legacy|35|1.057|—|—|—|3 / 1|1 / 3|34.5 / 0.0|
|supermarkets|tracker|35|0.800|—|—|—|3 / 2|1 / 2|34.5 / 0.0|
|supermarkets|detail|35|0.971|—|—|—|3 / 1|0 / 2|34.5 / 0.0|
|supermarkets|crowd|35|0.886|—|—|—|3 / 2|1 / 2|34.5 / 0.0|
|supermarkets|steady|35|0.886|—|—|—|3 / 2|1 / 2|34.5 / 0.0|
|doorways|legacy|19|0.737|—|—|—|1 / 0|0 / 1|18.7 / 0.0|
|doorways|tracker|19|0.632|—|—|—|1 / 0|0 / 1|18.7 / 0.0|
|doorways|detail|19|0.842|—|—|—|1 / 0|0 / 1|18.7 / 0.0|
|doorways|crowd|19|0.737|—|—|—|1 / 0|0 / 1|18.7 / 0.0|
|doorways|steady|19|0.737|—|—|—|1 / 0|0 / 1|18.7 / 0.0|
|checkouts|legacy|16|1.438|—|—|—|2 / 1|1 / 2|15.8 / 0.0|
|checkouts|tracker|16|1.000|—|—|—|2 / 2|1 / 1|15.8 / 0.0|
|checkouts|detail|16|1.125|—|—|—|2 / 1|0 / 1|15.8 / 0.0|
|checkouts|crowd|16|1.062|—|—|—|2 / 2|1 / 1|15.8 / 0.0|
|checkouts|steady|16|1.062|—|—|—|2 / 2|1 / 1|15.8 / 0.0|
|all-doorways|legacy|32|0.438|—|—|—|1 / 0|0 / 1|31.6 / 0.0|
|all-doorways|tracker|32|0.375|—|—|—|1 / 0|0 / 1|31.6 / 0.0|
|all-doorways|detail|32|0.500|—|—|—|1 / 0|0 / 1|31.6 / 0.0|
|all-doorways|crowd|32|0.438|—|—|—|1 / 0|0 / 1|31.6 / 0.0|
|all-doorways|steady|32|0.438|—|—|—|1 / 0|0 / 1|31.6 / 0.0|
|all-checkouts|legacy|18|1.667|—|—|—|2 / 1|1 / 2|17.7 / 0.0|
|all-checkouts|tracker|18|1.278|—|—|—|2 / 2|1 / 1|17.7 / 0.0|
|all-checkouts|detail|18|1.389|—|—|—|2 / 1|0 / 1|17.7 / 0.0|
|all-checkouts|crowd|18|1.333|—|—|—|2 / 2|1 / 1|17.7 / 0.0|
|all-checkouts|steady|18|1.333|—|—|—|2 / 2|1 / 1|17.7 / 0.0|
|all-stores|legacy|50|0.880|—|—|—|3 / 1|1 / 3|49.3 / 0.0|
|all-stores|tracker|50|0.700|—|—|—|3 / 2|1 / 2|49.3 / 0.0|
|all-stores|detail|50|0.820|—|—|—|3 / 1|0 / 2|49.3 / 0.0|
|all-stores|crowd|50|0.760|—|—|—|3 / 2|1 / 2|49.3 / 0.0|
|all-stores|steady|50|0.760|—|—|—|3 / 2|1 / 2|49.3 / 0.0|
|[door](door-legacy.json)|legacy|30|0.200|3 @ 22|3 @ 21.6|0.400|0 / 0|0 / 0|29.9 / 0.0|
|[door](door-tracker.json)|tracker|30|0.233|3 @ 22|4 @ 21.6|0.400|0 / 0|0 / 0|29.9 / 0.0|
|[door](door-detail.json)|detail|30|0.200|3 @ 22|4 @ 21.6|0.400|0 / 0|0 / 0|29.9 / 0.0|
|[door](door-crowd.json)|crowd|30|0.200|3 @ 22|3 @ 21.6|0.400|0 / 0|0 / 0|29.9 / 0.0|
|[door](door-steady.json)|steady|30|0.200|3 @ 22|3 @ 21.6|0.400|0 / 0|0 / 0|29.9 / 0.0|
|[queue](queue-legacy.json)|legacy|28|0.321|10 @ 23|9 @ 20.6|2.400|1 / 1|0 / 0|27.9 / 0.0|
|[queue](queue-tracker.json)|tracker|28|0.321|10 @ 23|10 @ 23.1|0.100|1 / 1|0 / 0|27.9 / 0.0|
|[queue](queue-detail.json)|detail|28|0.393|10 @ 23|9 @ 22.6|0.400|1 / 1|0 / 0|27.9 / 0.0|
|[queue](queue-crowd.json)|crowd|28|0.357|10 @ 23|10 @ 23.0|0.000|1 / 1|0 / 0|27.9 / 0.0|
|[queue](queue-steady.json)|steady|28|0.357|10 @ 23|10 @ 23.0|0.000|1 / 1|0 / 0|27.9 / 0.0|
|[normal](normal-legacy.json)|legacy|27|0.185|2 @ 7|2 @ 7.5|0.500|0 / 0|0 / 0|26.9 / 0.0|
|[normal](normal-tracker.json)|tracker|27|0.333|2 @ 7|3 @ 18.6|11.600|0 / 1|1 / 0|26.9 / 0.0|
|[normal](normal-detail.json)|detail|27|0.185|2 @ 7|3 @ 26.1|19.100|0 / 0|0 / 0|26.9 / 0.0|
|[normal](normal-crowd.json)|crowd|27|0.185|2 @ 7|3 @ 26.1|19.100|0 / 0|0 / 0|26.9 / 0.0|
|[normal](normal-steady.json)|steady|27|0.185|2 @ 7|3 @ 26.1|19.100|0 / 0|0 / 0|26.9 / 0.0|
|[dim](dim-legacy.json)|legacy|28|0.500|3 @ 7|3 @ 10.1|3.100|1 / 0|0 / 1|27.9 / 0.0|
|[dim](dim-tracker.json)|tracker|28|0.464|3 @ 7|4 @ 10.1|3.100|1 / 0|0 / 1|27.9 / 0.0|
|[dim](dim-detail.json)|detail|28|0.500|3 @ 7|4 @ 10.5|3.500|1 / 1|1 / 1|27.9 / 0.0|
|[dim](dim-crowd.json)|crowd|28|0.500|3 @ 7|4 @ 10.4|3.400|1 / 1|1 / 1|27.9 / 0.0|
|[dim](dim-steady.json)|steady|28|0.500|3 @ 7|4 @ 10.4|3.400|1 / 1|1 / 1|27.9 / 0.0|
|[stress](stress-legacy.json)|legacy|20|0.550|5 @ 0|5 @ 0.8|0.800|1 / 1|0 / 0|19.9 / 0.0|
|[stress](stress-tracker.json)|tracker|20|0.600|5 @ 0|6 @ 5.9|5.900|1 / 1|0 / 0|19.9 / 0.0|
|[stress](stress-detail.json)|detail|20|0.850|5 @ 0|7 @ 4.3|4.300|1 / 1|0 / 0|19.9 / 0.0|
|[stress](stress-crowd.json)|crowd|20|0.900|5 @ 0|8 @ 4.8|4.800|1 / 1|0 / 0|19.9 / 0.0|
|[stress](stress-steady.json)|steady|20|0.900|5 @ 0|8 @ 4.8|4.800|1 / 1|0 / 0|19.9 / 0.0|
|[later](later-legacy.json)|legacy|54|0.278|2 @ 13|3 @ 23.9|10.900|0 / 1|1 / 0|53.9 / 0.0|
|[later](later-tracker.json)|tracker|54|0.278|2 @ 13|3 @ 23.9|10.900|0 / 1|1 / 0|53.9 / 0.0|
|[later](later-detail.json)|detail|54|0.296|2 @ 13|3 @ 29.0|16.000|0 / 1|1 / 0|53.9 / 0.0|
|[later](later-crowd.json)|crowd|54|0.315|2 @ 13|3 @ 28.9|15.900|0 / 1|1 / 0|53.9 / 0.0|
|[later](later-steady.json)|steady|54|0.315|2 @ 13|3 @ 28.9|15.900|0 / 1|1 / 0|53.9 / 0.0|
|[entrance](entrance-legacy.json)|legacy|10|1.200|3 @ 3|3 @ 2.5|0.500|1 / 0|0 / 1|9.9 / 0.0|
|[entrance](entrance-tracker.json)|tracker|10|0.900|3 @ 3|3 @ 2.5|0.500|1 / 0|0 / 1|9.9 / 0.0|
|[entrance](entrance-detail.json)|detail|10|1.300|3 @ 3|3 @ 9.3|6.300|1 / 0|0 / 1|9.9 / 0.0|
|[entrance](entrance-crowd.json)|crowd|10|1.200|3 @ 3|3 @ 9.3|6.300|1 / 0|0 / 1|9.9 / 0.0|
|[entrance](entrance-steady.json)|steady|10|1.200|3 @ 3|3 @ 9.3|6.300|1 / 0|0 / 1|9.9 / 0.0|
|[entrance2](entrance2-legacy.json)|legacy|5|0.000|1 @ 3|1 @ 2.9|0.100|0 / 0|0 / 0|4.9 / 0.0|
|[entrance2](entrance2-tracker.json)|tracker|5|0.000|1 @ 3|1 @ 2.9|0.100|0 / 0|0 / 0|4.9 / 0.0|
|[entrance2](entrance2-detail.json)|detail|5|0.000|1 @ 3|1 @ 2.9|0.100|0 / 0|0 / 0|4.9 / 0.0|
|[entrance2](entrance2-crowd.json)|crowd|5|0.000|1 @ 3|1 @ 2.9|0.100|0 / 0|0 / 0|4.9 / 0.0|
|[entrance2](entrance2-steady.json)|steady|5|0.000|1 @ 3|1 @ 2.9|0.100|0 / 0|0 / 0|4.9 / 0.0|
|[exit](exit-legacy.json)|legacy|4|0.500|2 @ 0|2 @ 2.7|2.700|0 / 0|0 / 0|3.9 / 0.0|
|[exit](exit-tracker.json)|tracker|4|0.750|2 @ 0|3 @ 2.9|2.900|0 / 0|0 / 0|3.9 / 0.0|
|[exit](exit-detail.json)|detail|4|0.750|2 @ 0|2 @ 3.1|3.100|0 / 0|0 / 0|3.9 / 0.0|
|[exit](exit-crowd.json)|crowd|4|0.500|2 @ 0|3 @ 3.1|3.100|0 / 0|0 / 0|3.9 / 0.0|
|[exit](exit-steady.json)|steady|4|0.500|2 @ 0|3 @ 3.1|3.100|0 / 0|0 / 0|3.9 / 0.0|
|[checkout](checkout-legacy.json)|legacy|4|3.250|5 @ 0|4 @ 2.1|2.100|1 / 1|1 / 1|3.9 / 0.0|
|[checkout](checkout-tracker.json)|tracker|4|2.000|5 @ 0|6 @ 1.5|1.500|1 / 1|0 / 0|3.9 / 0.0|
|[checkout](checkout-detail.json)|detail|4|2.250|5 @ 0|5 @ 1.1|1.100|1 / 1|0 / 0|3.9 / 0.0|
|[checkout](checkout-crowd.json)|crowd|4|1.750|5 @ 0|6 @ 0.9|0.900|1 / 1|0 / 0|3.9 / 0.0|
|[checkout](checkout-steady.json)|steady|4|1.750|5 @ 0|6 @ 0.9|0.900|1 / 1|0 / 0|3.9 / 0.0|
|[lane](lane-legacy.json)|legacy|12|0.833|3 @ 0|3 @ 2.5|2.500|1 / 0|0 / 1|11.9 / 0.0|
|[lane](lane-tracker.json)|tracker|12|0.667|3 @ 0|4 @ 2.5|2.500|1 / 1|1 / 1|11.9 / 0.0|
|[lane](lane-detail.json)|detail|12|0.750|3 @ 0|3 @ 0.8|0.800|1 / 0|0 / 1|11.9 / 0.0|
|[lane](lane-crowd.json)|crowd|12|0.833|3 @ 0|3 @ 0.8|0.800|1 / 1|1 / 1|11.9 / 0.0|
|[lane](lane-steady.json)|steady|12|0.833|3 @ 0|3 @ 0.8|0.800|1 / 1|1 / 1|11.9 / 0.0|
|[lobby](lobby-legacy.json)|legacy|13|0.000|1 @ 9|1 @ 8.9|0.100|0 / 0|0 / 0|12.9 / 0.0|
|[lobby](lobby-tracker.json)|tracker|13|0.000|1 @ 9|1 @ 8.9|0.100|0 / 0|0 / 0|12.9 / 0.0|
|[lobby](lobby-detail.json)|detail|13|0.000|1 @ 9|1 @ 8.9|0.100|0 / 0|0 / 0|12.9 / 0.0|
|[lobby](lobby-crowd.json)|crowd|13|0.000|1 @ 9|1 @ 8.9|0.100|0 / 0|0 / 0|12.9 / 0.0|
|[lobby](lobby-steady.json)|steady|13|0.000|1 @ 9|1 @ 8.9|0.100|0 / 0|0 / 0|12.9 / 0.0|
|[register](register-legacy.json)|legacy|2|3.500|4 @ 0|1 @ 0.4|0.400|0 / 0|0 / 0|1.9 / 0.0|
|[register](register-tracker.json)|tracker|2|3.500|4 @ 0|1 @ 0.4|0.400|0 / 0|0 / 0|1.9 / 0.0|
|[register](register-detail.json)|detail|2|3.500|4 @ 0|1 @ 0.4|0.400|0 / 0|0 / 0|1.9 / 0.0|
|[register](register-crowd.json)|crowd|2|3.500|4 @ 0|1 @ 0.4|0.400|0 / 0|0 / 0|1.9 / 0.0|
|[register](register-steady.json)|steady|2|3.500|4 @ 0|1 @ 0.4|0.400|0 / 0|0 / 0|1.9 / 0.0|

## CPU measurements

One ONNX Runtime thread per detector. All frames decoded, no warmup or skips. Latency covers resize, inference, box decoding and suppression. FPS includes video decode and RSS sampling, excludes model load, association, export and UI. RSS is sampled after frames in a process that runs Tiny then M. Hosts can vary across clips.

|Camera|Detector|Frames|p50 / p95 ms|Decode + detect FPS|Peak RSS MiB|CPU|
|---|---|---:|---|---:|---:|---|
|door|YOLOX-Tiny 0.1.1rc0|300|81.5 / 82.4|11.87|260.0|AMD EPYC 7763 64-Core Processor|
|door|YOLOX-M 0.1.1rc0|300|849.7 / 853.9|1.17|521.1|AMD EPYC 7763 64-Core Processor|
|queue|YOLOX-Tiny 0.1.1rc0|280|35.1 / 36.3|27.22|270.3|AMD EPYC 9V45 96-Core Processor|
|queue|YOLOX-M 0.1.1rc0|280|347.0 / 367.9|2.85|477.4|AMD EPYC 9V45 96-Core Processor|
|normal|YOLOX-Tiny 0.1.1rc0|270|35.9 / 37.0|26.24|270.3|AMD EPYC 9V45 96-Core Processor|
|normal|YOLOX-M 0.1.1rc0|270|362.2 / 377.7|2.74|522.2|AMD EPYC 9V45 96-Core Processor|
|dim|YOLOX-Tiny 0.1.1rc0|280|68.7 / 69.8|14.19|278.2|AMD EPYC 9V74 80-Core Processor|
|dim|YOLOX-M 0.1.1rc0|280|706.7 / 708.9|1.41|520.0|AMD EPYC 9V74 80-Core Processor|
|stress|YOLOX-Tiny 0.1.1rc0|200|32.5 / 33.2|29.44|277.8|AMD EPYC 9V45 96-Core Processor|
|stress|YOLOX-M 0.1.1rc0|200|322.6 / 341.9|3.07|517.9|AMD EPYC 9V45 96-Core Processor|
|later|YOLOX-Tiny 0.1.1rc0|540|33.1 / 34.9|28.28|269.1|AMD EPYC 9V45 96-Core Processor|
|later|YOLOX-M 0.1.1rc0|540|336.3 / 360.7|2.95|457.5|AMD EPYC 9V45 96-Core Processor|
|entrance|YOLOX-Tiny 0.1.1rc0|100|44.9 / 47.2|20.24|269.4|Intel(R) Xeon(R) 6975P-C|
|entrance|YOLOX-M 0.1.1rc0|100|427.4 / 435.0|2.31|519.0|Intel(R) Xeon(R) 6975P-C|
|entrance2|YOLOX-Tiny 0.1.1rc0|50|78.8 / 82.2|12.27|276.8|AMD EPYC 9V74 80-Core Processor|
|entrance2|YOLOX-M 0.1.1rc0|50|818.8 / 832.0|1.22|518.8|AMD EPYC 9V74 80-Core Processor|
|exit|YOLOX-Tiny 0.1.1rc0|40|69.8 / 74.4|13.57|277.8|AMD EPYC 9V74 80-Core Processor|
|exit|YOLOX-M 0.1.1rc0|40|714.0 / 725.9|1.39|519.3|AMD EPYC 9V74 80-Core Processor|
|checkout|YOLOX-Tiny 0.1.1rc0|40|43.0 / 48.3|21.27|275.7|Intel(R) Xeon(R) 6975P-C|
|checkout|YOLOX-M 0.1.1rc0|40|421.9 / 431.3|2.35|518.4|Intel(R) Xeon(R) 6975P-C|
|lane|YOLOX-Tiny 0.1.1rc0|120|69.3 / 70.6|13.76|270.0|AMD EPYC 9V74 80-Core Processor|
|lane|YOLOX-M 0.1.1rc0|120|709.0 / 713.9|1.40|520.3|AMD EPYC 9V74 80-Core Processor|
|lobby|YOLOX-Tiny 0.1.1rc0|130|145.2 / 322.3|5.98|219.6|AMD EPYC 9V74 80-Core Processor|
|lobby|YOLOX-M 0.1.1rc0|130|1828.5 / 3230.8|0.50|497.2|AMD EPYC 9V74 80-Core Processor|
|register|YOLOX-Tiny 0.1.1rc0|20|145.4 / 451.4|4.33|221.0|AMD EPYC 9V74 80-Core Processor|
|register|YOLOX-M 0.1.1rc0|20|1903.6 / 4095.5|0.45|501.7|AMD EPYC 9V74 80-Core Processor|
