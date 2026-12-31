"""No recording-specific logic. Deterministic motion tests for reviewed proposals."""

import pytest

from storeflow.benchmark import base_config
from storeflow.pipeline import replay


def run(feet, **options):
    cfg = base_config("door").model_copy(
        update=dict(
            guard=True,
            crowd=True,
            coverage=True,
            initial=2,
            line=((0.1, 0.65), (0.9, 0.65)),
            **options,
        )
    )
    rows = []
    for i, y in enumerate(feet):
        values = [] if y is None else (y if isinstance(y, list) else [y])
        rows.append(
            (
                i / 10,
                [
                    (0.25 + j * 0.4, 0.15, 0.45 + j * 0.4, foot, 0.91)
                    for j, foot in enumerate(values)
                ],
            )
        )
    return replay("test", cfg, rows, 960, 540, 10, len(rows) / 10, "")


def test_cart_foot_jump_held_and_occupancy_unknown():
    data = run([0.5] * 4 + [0.83] * 6)
    assert [e["proposed"] for e in data["events"] if "proposed" in e] == ["entry"]
    assert data["summary"]["held"] == 1
    assert data["frames"][3]["occupancy"] == 2
    assert data["frames"][4]["occupancy"] is None
    assert data["summary"]["entries"] == 0


def test_single_excursion_does_not_arm_a_return_after_a_gap():
    data = run([0.61, 0.61, None, None, None, 0.68, 0.62, 0.6, 0.58, 0.56])
    assert data["summary"]["held"] == 2
    assert data["summary"]["entries"] == data["summary"]["exits"] == 0


def test_simultaneous_passages_pause_reversal_and_short_occlusion():
    values = [
        0.54,
        0.58,
        0.62,
        0.64,
        0.65,
        0.66,
        0.65,
        None,
        0.68,
        0.7,
        0.73,
        0.74,
        0.75,
        0.73,
        0.69,
        0.66,
        0.62,
        0.6,
        0.58,
        0.54,
    ]
    data = run([None if y is None else [y, y] for y in values])
    assert data["summary"]["held"] == 0
    assert data["summary"]["entries"] == data["summary"]["exits"] == 2
    assert [data["frames"][i]["occupancy"] for i in (7, 8, 16)] == [2, 4, 2]


def test_review_boundaries_and_gap():
    data = run([0.6, 0.68] + [None] * 2)
    assert data["summary"]["held"] == 1 and data["summary"]["entries"] == 0
    cfg = base_config("door").model_copy(update=dict(guard=True, crowd=True))
    boxes = [(0.52, 0.3, 0.68, 0.7, 0.9)]
    later = [(0.62, 0.3, 0.78, 0.7, 0.9)]
    data = replay(
        "gap",
        cfg,
        [(0, boxes), (0.1, boxes), (4, later), (4.1, later)],
        960,
        540,
        10,
        4.2,
        "",
    )
    assert [e["kind"] for e in data["events"]] == ["gap", "recovery"]
    assert data["summary"]["entries"] == 0


def test_guard_cannot_be_silently_ignored():
    from storeflow.engine import Config, Engine

    with pytest.raises(ValueError, match="either Guard or Steady"):
        Config(**base_config("door").model_dump(), guard=True, steady=True)
    with pytest.raises(ValueError, match="recorded replay"):
        Engine(base_config("door").model_copy(update=dict(guard=True)))


def test_paired_proposals_and_machine_readable_decisions():
    from storeflow.pipeline import read
    from storeflow.evaluate import measure

    for name in ("entrance", "carts", "high"):
        base = read(f"results/guard/{name}-crowd.json")
        guard = read(f"results/guard/{name}-guard.json")
        assert {**base["config"], "guard": True} == guard["config"]
        assert base["sha256"] == guard["sha256"]
        assert base["timing"] == guard["timing"]
        assert base["summary"]["audit"] == guard["summary"]["audit"]
        assert base["summary"]["alerts"] == guard["summary"]["alerts"]
        assert measure(guard, read(f"fixtures/{name}.json")) == guard["metrics"]
        assert guard["summary"]["held"] == sum("proposed" in e for e in guard["events"])

        def proposals(run):
            return [
                (e["epoch"], e["t"], e["track"], e.get("proposed", e["kind"]))
                for e in run["events"]
                if "proposed" in e or e["kind"] in ("entry", "exit")
            ]

        assert proposals(base) == proposals(guard)
        if name in ("entrance", "carts"):
            assert guard == read(f"web/sample/{name}.json")
            for old, new in zip(base["frames"], guard["frames"], strict=True):
                for k in ("tracks", "queue", "visible", "alert", "epoch", "t"):
                    assert old[k] == new[k]


def test_scores_reproduced_and_groups_balanced():
    from storeflow.pipeline import read
    from storeflow.guard_benchmark import OLD, NEW, DEST, GROUPS, PROFILES
    from storeflow.evaluate import aggregate, source
    import hashlib

    scores = read(DEST / "scores.json")
    for name in OLD + NEW:
        for profile in PROFILES:
            evidence = read(DEST / f"{name}-{profile}.json")
            assert evidence["metrics"] == scores[name][profile]
            assert (
                evidence["sha256"]
                == hashlib.sha256(source(name).read_bytes()).hexdigest()
            )
        assert scores[name]["guard"]["tp"] <= scores[name]["crowd"]["tp"]
        assert scores[name]["guard"]["queue_abs"] == scores[name]["crowd"]["queue_abs"]
    for group, names in GROUPS.items():
        for p in PROFILES:
            assert scores[group][p] == aggregate([scores[n][p] for n in names])


def test_estimated_line_time_does_not_change_confirmation():
    data = run([0.56, 0.6, 0.64, 0.66, 0.655, 0.66, 0.68, 0.70, 0.71])
    event = next(e for e in data["events"] if e["kind"] == "entry")
    assert event["line_time"] == pytest.approx(0.25)
    assert event["t"] == 0.6
    assert data["frames"][5]["entries"] == 0
    assert data["frames"][6]["entries"] == 1
