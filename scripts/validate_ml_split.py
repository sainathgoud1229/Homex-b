"""Check a private participant manifest against an audit JSON. No footage is read."""
import csv
import json
import re
import sys
from pathlib import Path

SPLITS = {"train", "validation", "test"}
UNKNOWN = {"unknown", "pending", "none", "na", "unassigned", "tbd", "null", "n/a", "-"}


def check(videos, rows):
    issues, owners, seen, active = [], {}, set(), {}
    index = {v["file"]: v for v in videos}
    if not videos:
        issues.append("empty inventory")
    for row in rows:
        name = row["file"]
        if name not in index or name in seen:
            issues.append(f"unknown or repeated manifest row: {name}")
            continue
        seen.add(name)
        v = index[name]
        if row["sha256"] != v["sha256"]:
            issues.append(f"source changed: {name}")
        split = row["split"].strip().lower()
        if split == "exclude":
            continue
        if split not in SPLITS:
            issues.append(f"unassigned: {name}")
            continue
        active[name] = split
        if v["status"] != "decoded" or row["type"] != "real":
            issues.append(f"fixture or unresolved decode: {name}")
        for field in ("permission", "labels", "identity_review"):
            if row[field] != "verified":
                issues.append(f"{field} unverified: {name}")
        for field in ("camera", "lighting", "occlusion", "movement"):
            if row[field].strip().lower() in UNKNOWN | {""}:
                issues.append(f"{field} missing: {name}")
        groups = [("participant",p) for p in row["participants"].split(";")]
        groups += [("source",row["source_group"]), ("file hash",v["sha256"])]
        for kind,code in groups:
            code = code.strip().casefold()
            if code in UNKNOWN or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",code):
                issues.append(f"invalid {kind}: {name}")
            elif owners.setdefault((kind,code),split) != split:
                issues.append(f"{kind} appears in multiple splits: {name}")
    for name in index.keys()-seen:
        issues.append(f"missing row: {name}")
    for name, split in active.items():
        for other in index[name].get("shared_unique_frames",{}):
            if other in active and active[other] != split:
                issues.append(f"exact frame overlap requires review: {name} and {other}")
    if not {"validation","test"} <= set(active.values()):
        issues.append("need separate validation and test groups for model comparison")
    return sorted(set(issues))


if __name__ == "__main__":
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
    with open(sys.argv[2], newline="", encoding="utf-8-sig") as f:
        errors = check(report["videos"],csv.DictReader(f))
    if errors:
        print(*errors,sep="\n")
        raise SystemExit(1)
    print("Manifest consistency checks passed. Human verification still required.")
