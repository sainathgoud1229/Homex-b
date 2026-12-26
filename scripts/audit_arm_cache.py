"""Explain Step 66 experimental phase gates without joining gaps or using video."""
import json
import math
import sys
from collections import Counter
from pathlib import Path


def inspect(samples):
    counts = Counter()
    last = previous = phase = high = low = None
    for i, t, value in samples:
        if not math.isfinite(t) or (last and (i <= last[0] or t <= last[1])):
            raise ValueError("Invalid sample clock")
        if last and (i != last[0] + 1 or t-last[1] > .25):
            if phase == "high" and low is not None:
                counts["broken_before_return"] += 1
            previous = phase = high = low = None
        last = (i, t)
        if value is None or not math.isfinite(value) or not 0 <= value <= 180:
            if phase == "high" and low is not None:
                counts["broken_before_return"] += 1
            previous = phase = high = low = None
            continue
        mark = "low" if value <= 50 else "high" if value >= 105 else None
        if mark and previous and previous[0] == mark and phase != mark:
            edge = previous[1]
            counts[mark] += 1
            if mark == "high":
                high = edge if phase == "low" else None
            else:
                if high is not None and low is not None:
                    if min(high-low, edge-high) < .25:
                        counts["short_phase"] += 1
                    elif edge-low > 6:
                        counts["long_cycle"] += 1
                    else:
                        counts["accepted"] += 1
                low, high = edge, None
            phase = mark
        previous = (mark, t)
    if phase == "high" and low is not None:
        counts["ended_before_return"] += 1
    return counts


def main(folder):
    for stride in (6, 4):
        r = json.loads((folder / f"stride{stride}.json").read_text())
        if r["stride"] != stride or r["clock"] != "source_verified":
            raise ValueError("Unexpected replay report")
        expected = {(a["track_id"], a["region"]): a["complete_cycles"] for a in r["experimental"]}
        print("Source sampling Hz", round(r["source_fps"]/stride, 3))
        for a in r["angle_cache"]:
            key = a["track_id"], a["region"]
            counts = inspect(a["samples"])
            if counts["accepted"] != expected.pop(key):
                raise ValueError("Phase count disagrees with Step 66")
            print(*key, dict(counts))
        if any(expected.values()):
            raise ValueError("Missing cached samples")
    print("Only consecutive observations used. Counts describe detector phases, not accuracy.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
