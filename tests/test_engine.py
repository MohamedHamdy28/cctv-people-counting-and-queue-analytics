import sqlite3

import pytest
from storeflow.engine import Config, Engine, intersects
from storeflow.evaluate import match, aggregate
from storeflow.pipeline import save, read, replay, cell


def cfg(**kw):
    return Config(
        **(
            dict(
                id="door",
                name="Store",
                line=[[0.5, 0.9], [0.5, 0.2]],
                zone=[[0.3, 0.3], [0.7, 0.3], [0.7, 0.85], [0.3, 0.85]],
                threshold=1,
                hold=0.2,
                enter_s=0.1,
                exit_s=0.1,
                confirm=1,
                deadband=0.025,
                initial=0,
                coverage=True,
                max_missed=2,
            )
            | kw
        )
    )


def box(x, y=0.6, s=0.9):
    return (x - 0.12, y - 0.28, x + 0.12, y, s)


def walk(xs, **kw):
    engine = Engine(cfg(**kw))
    for i, x in enumerate(xs):
        engine.step(i / 10, [box(x)])
    return engine


@pytest.mark.parametrize(
    "route",
    [
        [0.5] * 20,
        [0.48, 0.51, 0.49, 0.52, 0.5],
        [0.42, 0.48, 0.51, 0.47, 0.42],
        [0.35, 0.41, 0.47, 0.41, 0.35],
        [0.38, 0.43, 0.46, 0.5, 0.5, 0.49, 0.5, 0.46, 0.4],
    ],
)
def test_pause_jitter_and_turn(route):
    e = walk(route)
    assert (e.entries, e.exits) == (0, 0)


def test_direction_and_no_cooldown():
    e = walk([0.4, 0.45, 0.5, 0.55, 0.6, 0.55, 0.5, 0.45, 0.4])
    assert (e.entries, e.exits, e.occupancy) == (1, 1, 0)
    assert walk([0.4, 0.46, 0.54, 0.6], line=[[0.5, 0.2], [0.5, 0.9]]).exits == 1
    assert walk([0.4, 0.45, 0.55], coverage=False).occupancy is None
    assert walk([0.4, 0.45, 0.55], initial=None).occupancy is None


def test_segment_and_parallel():
    e = Engine(cfg())
    for i in range(9):
        e.step(i, [box(0.4 + 0.025 * i, 0.95), box(0.33, 0.32 + 0.05 * i)])
    assert e.entries == e.exits == 0
    assert not intersects((0, 0), (1, 1), (2, 2), (3, 3))


def test_paired_and_duplicates():
    e = Engine(cfg())
    for i in range(9):
        x = 0.38 + i * 0.03
        e.step(i, [box(x, 0.45), box(x, 0.45), box(1 - x, 0.84)])
    assert e.entries == e.exits == 1
    assert e.previous["visible"] == 2


def test_partial_loss_and_expiry():
    e = Engine(cfg())
    for i, x in enumerate([0.4, 0.45, None, 0.55, 0.6]):
        e.step(i / 10, [] if x is None else [box(x, s=0.19 if i == 3 else 0.95)])
    assert e.entries == 1
    e = Engine(cfg(max_missed=1))
    for i, b in enumerate([[box(0.45)], [], [], [box(0.55)]]):
        e.step(i / 10, b)
    assert e.entries == 0 and e.events[0]["kind"] == "review"
    assert e.previous["tracks"][0]["id"] == 2


def test_gap_recovery_and_reconciliation():
    e = Engine(cfg())
    e.step(0, [box(0.41)])
    e.step(0.1, [box(0.43)])
    e.step(0.3, [box(0.45)])
    e.gap(0.4)
    e.gap(0.5)
    assert e.occupancy is None and not e.alert
    with pytest.raises(ValueError):
        e.step(0.6, [])
    e.recover(15)
    e.step(15.1, [box(0.58)])
    assert e.entries == 0 and e.previous["above"] == 0.2 and e.epoch == 1
    e.correct(15.2, 7)
    assert e.occupancy == 7
    assert [r["kind"] for r in e.events] == [
        "alert",
        "gap",
        "clear",
        "recovery",
        "correction",
    ]
    assert walk([0.62, 0.56, 0.48, 0.4]).occupancy is None


def test_alert_hold_rearm_and_duplicate_frame():
    e = Engine(cfg())
    for i in range(14):
        t = i / 10
        row = e.step(t, [box(0.4)] if i < 5 or i > 7 else [])
        assert e.step(t, []) == row
    assert [r["kind"] for r in e.events] == ["alert", "clear", "alert"]
    assert e.previous["above"] == 0.9


def test_matching():
    def a(t, k="entry"):
        return {"t": t, "kind": k}

    assert match([a(1), a(2)], [a(1.7), a(2.9)])["tp"] == 2
    s = match([a(1)], [a(0.8), a(1), a(1, "exit"), a(5)])
    assert (s["duplicates"], s["false"], s["tp"]) == (1, 2, 1)
    assert match([a(1)], [])["missed"] == 1
    assert aggregate([])["f1"] is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"line": [(0, 0), (0, 0)]},
        {"zone": [(0, 0), (1, 1), (1, 0), (0, 1)]},
        {"zone": [(0, 0), (1, 1), (1, 0), (0.1, 0.95)]},
        {"zone": [(0, 0), (1, 0), (0.5, 0)]},
        {"id": "../x"},
        {"scale": 480},
    ],
)
def test_reject(overrides):
    with pytest.raises(ValueError):
        cfg(**overrides)


def test_database_reopen_idempotent(tmp_path):
    d = read("web/sample/door.json")
    db = tmp_path / "store.sqlite"
    save(d, db)
    save(d, db)
    with sqlite3.connect(db) as con:
        assert con.execute("select count(*) from events").fetchone()[0] == len(
            d["events"]
        )
        assert con.execute("select count(*) from metrics").fetchone()[0] == len(
            d["frames"]
        )
        assert con.execute("select count(*) from runs").fetchone()[0] == 1
    assert cell("  =cmd").startswith("'")
    assert cell(None) == "unknown"


def test_pts_and_gap():
    d = replay(
        "abc",
        cfg(),
        [(0, [box(0.42)]), (0.13, [box(0.46)]), (9, [box(0.54)])],
        960,
        540,
        10,
        9.1,
        "video.mp4",
    )
    assert [r["kind"] for r in d["events"]] == ["gap", "recovery"]
    assert d["summary"]["missing_s"] == 8.77


def test_pilot_labels(tmp_path):
    from pathlib import Path
    from storeflow.review import check

    d = read("web/sample/door.json")
    check(d, tmp_path)
    assert (tmp_path / "review.csv").exists()
    check(d, tmp_path, Path("fixtures/door.json"))
    assert d["summary"]["reference_source"] == "ai-assisted"
    assert d["summary"]["passage_check"]["tp"] == d["summary"]["comparison"]["tp"]
    assert d["summary"]["sample_mae"] == d["summary"]["comparison"]["mae"]
    (tmp_path / "review.csv").write_text("t,observed\n0.0,0\n")
    check(d, tmp_path, tmp_path / "review.csv")
    assert d["summary"]["reference_source"] == "human"
