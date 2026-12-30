"""Epoch-bound manual headcounts, delivered locally to the owning camera thread."""

import json
from pathlib import Path
import re
from time import monotonic
import uuid


def request(folder: Path, camera: str, count: str):
    if not count.isascii() or not count.isdecimal() or len(count) > 7:
        raise ValueError("Use a nonnegative headcount of up to seven digits")
    path = folder / "live.json"
    if not path.exists():
        raise ValueError("No active run")
    run = json.loads(path.read_text())
    if run["mode"] != "live" or not run.get("allow_reconciliation"):
        raise ValueError(
            "Reconciliation needs an active run outside evidence generation"
        )
    if camera not in {"door", "queue"} or camera not in run["cameras"]:
        raise ValueError("Choose an active camera")
    current = run["cameras"][camera]
    if (
        current["state"] != "online"
        or not current["config"]["coverage"]
        or not current["frames"]
    ):
        raise ValueError("The camera must be online with complete entrance coverage")
    if not re.fullmatch(r"live-[a-f0-9]{12}", run["id"]):
        raise ValueError("Invalid run identifier")
    item = dict(
        epoch=current["frames"][-1]["epoch"], count=int(count), requested=monotonic()
    )
    target = folder / f"{run['id']}-{camera}.reconcile"
    temp = target.with_suffix(f".{uuid.uuid4().hex}.part")
    temp.write_text(json.dumps(item))
    try:
        target.hardlink_to(temp)
    except FileExistsError:
        raise ValueError("A correction is already pending for this camera") from None
    finally:
        temp.unlink(missing_ok=True)


def apply(path, engine, frame, received):
    if not path.exists():
        return
    try:
        command = json.loads(path.read_text())
        age = received - command["requested"]
        if age < 0:
            return  # This frame predates the headcount.
        if command["epoch"] != engine.epoch or age > 3:
            raise ValueError("Observation expired")
        engine.correct(frame["t"], command["count"])
        frame["occupancy"] = engine.occupancy
    except (TypeError, ValueError, KeyError):
        engine.emit(
            frame["t"], "review", "Headcount expired or invalid. Confirm again."
        )
    path.unlink(missing_ok=True)
