"""Recompute endpoint agreement from Step 2.4 signals, without AI draft labels."""

import csv
import json
from pathlib import Path
import sys
from scripts.benchmarks.front_raise.events import counts, metrics
from scripts.benchmarks.front_raise.rules import detect


def compare(directory):
    def records(name):
        with (directory / name).open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    videos = records("video_audit.csv")
    meta = {v["sha256"]: v for v in videos}
    cases = json.loads((directory / "signals.json").read_text(encoding="utf-8"))
    if (
        len(cases) != 23
        or len(videos) != 23
        or len(meta) != 23
        or set(meta) != {c["sha256"] for c in cases}
    ):
        raise ValueError("Expected exactly the same 23 distinct videos")
    references = {v["video"]: [] for v in videos}
    intervals = records("cycle_inventory.csv")
    if len(intervals) != 104 or len(references) != 23:
        raise ValueError("Unexpected reference set")
    for row in intervals:
        references[row["video"]].append(int(row["source_end_frame"]))
    results = {}
    for field, name in enumerate(("rest30", "right_wrist", "both_wrists"), start=1):
        rows = []
        usable = controls = 0
        for case in cases:
            video = meta[case["sha256"]]
            fps = float(video["fps"])
            ends = references[video["video"]]
            control = video["action"] != "frontraise"
            if (
                bool(ends) == control
                or len(ends) != len(set(ends))
                or any(t < 0 or t > int(video["frames"]) for t in ends)
            ):
                raise ValueError("Invalid endpoint inventory")
            if (
                int(video["samples"]) != case["samples"]
                or abs(case["hz"] - fps / int(video["step"])) > 1e-4
            ):
                raise ValueError("Sampling metadata mismatch")
            blocks = case["blocks"]
            pred = detect(blocks, case["hz"], field)
            usable += sum(r[field] is not None for block in blocks for r in block)
            if control:
                controls += len(pred)
            rows.append(counts([t / fps for t in ends], pred))
        results[name] = dict(**metrics(rows), usable=usable, control_triggers=controls)
    return results


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply an extracted Step 2.4 directory")
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
