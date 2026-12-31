"""Optional local reference comparison, independent of detector inputs."""

import csv
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    t: float = Field(ge=0)
    count: int = Field(ge=0, le=10000)


class Passage(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    t: float = Field(ge=0)
    kind: Literal["entry", "exit"]


class Reference(BaseModel):
    source: Literal["human", "ai-assisted", "renderer"] = "ai-assisted"
    queue: list[Sample] = Field(default_factory=list, max_length=36000)
    crossings: list[Passage] | None = Field(default=None, max_length=2000)


def check(data, folder, reference=None):
    from .evaluate import match

    values = {row["t"]: row["queue"] for row in data["frames"]}
    if reference is None:
        with (folder / "review.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["t", "observed"])
            points = list(values)
            for i in range(0, len(points), max(1, len(points) // 12)):
                writer.writerow([points[i], ""])
        return
    if reference.suffix.lower() == ".csv":
        with reference.open(encoding="utf-8-sig", newline="") as f:
            ref = Reference(
                source="human",
                queue=[
                    dict(t=r["t"], count=r["observed"])
                    for r in csv.DictReader(f)
                    if r["observed"].strip()
                ],
            )
    else:
        ref = Reference.model_validate_json(reference.read_text())
    if not ref.queue and ref.crossings is None:
        raise ValueError("No annotations supplied")
    if len({r.t for r in ref.queue}) != len(ref.queue) or any(
        r.t not in values for r in ref.queue
    ):
        raise ValueError("Use unique sample times from counts.csv")
    if any(p.t > data["duration"] for p in ref.crossings or []):
        raise ValueError("Reference passage outside the clip")
    audit = [dict(t=r.t, count=r.count, predicted=values[r.t]) for r in ref.queue]
    summary = data["summary"]
    summary.update(audit=audit, reference_source=ref.source)
    if audit:
        summary["sample_mae"] = sum(
            abs(x["predicted"] - x["count"]) for x in audit
        ) / len(audit)
    if ref.crossings is not None:
        pred = [e for e in data["events"] if e["kind"] in ("entry", "exit")]
        summary["passage_check"] = match([e.model_dump() for e in ref.crossings], pred)


def main():
    from .pipeline import OUT, read, export, dump, save
    from .report import report
    import argparse
    import re

    p = argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("reference", type=Path)
    args = p.parse_args()
    if not re.fullmatch("[0-9a-f]{16}", args.run):
        p.error("Use a local recording run ID.")
    folder = OUT / args.run
    data = read(folder / "replay.json")
    summary = data["summary"]
    for key in ("audit", "sample_mae", "reference_source", "passage_check"):
        summary.pop(key, None)
    check(data, folder, args.reference)
    report(data, folder / "video.mp4", folder / "report.html")
    export(data, folder)
    save(data)
    dump(folder / "replay.json", data)
    print("Updated", folder / "report.html")


if __name__ == "__main__":
    main()
