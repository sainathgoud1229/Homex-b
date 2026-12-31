"""Compare frozen public detections under two assignment orders."""

import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
from scipy.optimize import linear_sum_assignment
from cascade import ActiveFirst, PersonTracker

HASHES = {
    "TUD-Campus.det": "99ab27c988173b6b6fc7b9f1dcc5320e8dc94223cf3cce293682b906c065979e",
    "TUD-Campus.gt": "6ea5c56dffa72db2d286bf3c4593465583bfe43e9ecaa110001ccce2c4d10e39",
    "TUD-Stadtmitte.det": "945b906548a09b0b5f7a39befe11f96860b0a92dca25d6df813ec73e1246f473",
    "TUD-Stadtmitte.gt": "009b3ef8df68c963fd8104350083fd6bc9798b6b435858b99dbd1385cfbde873",
}


def assess(frames, gt, cls):
    tr = cls()
    prev = {}
    old = {}
    pairs = Counter()
    present = defaultdict(set)
    changes = []
    total = pred = matched = returns = same = adjacent = wrong = 0
    overlaps = overlap_hits = 0
    for t, (frame, g) in enumerate(zip(frames, gt, strict=True), 1):
        people = tr.update([dict(bbox=x) for x in frame])
        ids = [p["track_id"] for p in people]
        assert None not in ids and len(set(ids)) == len(ids)
        total += len(g)
        pred += len(frame)
        w = np.zeros((len(g), len(frame)))
        for i, r in enumerate(g):
            for j, x in enumerate(frame):
                v = tr._iou(r[1:], x)
                if v >= 0.5:
                    w[i, j] = len(g) + 1 + v
                    pairs[r[0], ids[j]] += 1
        hits = {
            j: g[i][0]
            for i, j in zip(*linear_sum_assignment(w, maximize=True))
            if w[i, j]
        }

        matched += len(hits)
        crowded = {
            r[0]
            for r in g
            if any(s[0] != r[0] and tr._iou(r[1:], s[1:]) > 0.1 for s in g)
        }
        overlaps += len(crowded)
        overlap_hits += len(crowded & set(hits.values()))
        now = {}
        for j, person in hits.items():
            k = ids[j]
            present[k].add(person)
            if person in prev:
                last, b = prev[person]
                gap = t - last - 1
                if gap:
                    returns += 1
                    same += int(b == k)
                if b != k:
                    changes.append(
                        dict(
                            frame=t,
                            person=person,
                            old_id=b,
                            new_id=k,
                            gap=gap,
                            overlap=person in crowded,
                        )
                    )
            prev[person] = (t, k)
            if k in old and len(frame) > 1 and people[j]["track_confirmed"]:
                adjacent += 1
                wrong += int(old[k] != person)
            if people[j]["track_confirmed"]:
                now[k] = person
        old = now
    mat = np.array(
        [
            [pairs[i, j] for j in sorted({j for i, j in pairs})]
            for i in sorted({i for i, j in pairs})
        ]
    )
    idtp = int(mat[linear_sum_assignment(mat, maximize=True)].sum()) if mat.size else 0
    return dict(
        gt=total,
        pred=pred,
        matched=matched,
        misses=total - matched,
        unmatched=pred - matched,
        overlap_hits=overlap_hits,
        overlap_labels=overlaps,
        idtp=idtp,
        idf1=round(200 * idtp / (total + pred), 2),
        switches=len(changes),
        overlap_switches=sum(r["overlap"] for r in changes),
        returns=returns,
        same_id_returns=same,
        mixed_ids=sum(len(x) > 1 for x in present.values()),
        correct_links=adjacent - wrong,
        cross_links=wrong,
    ), changes


def exercise(c, cls):
    from scripts.benchmarks.front_raise.rules import detect

    tr = cls()
    prev = None
    blocks = []
    for i, (gate, n, people) in enumerate(c["rows"]):
        p = tr.update(
            [
                dict(bbox=x[2] if x[1] in ("eligible", "unconfirmed") else None)
                for x in people
            ]
        )
        if cls is PersonTracker:
            assert [(x["track_id"], x["track_confirmed"]) for x in p] == [
                (x[0], x[1] == "eligible") for x in people
            ]
        if (
            gate not in ("eligible", "unconfirmed")
            or n != 1
            or len(p) != 1
            or not p[0]["track_confirmed"]
        ):
            prev = None
            continue
        tid = p[0]["track_id"]
        if tid != prev:
            blocks.append([])
        blocks[-1].append([i, people[0][3]])
        prev = tid
    return dict(
        clip=c["id"],
        tracker=cls.__name__,
        blocks=len(blocks),
        usable=sum(v is not None for block in blocks for _, v in block),
        returns=[round(t, 6) for t in detect(blocks, c["hz"], 1)],
    )


def read(root, name):
    path = root / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[name]:
        raise ValueError(f"Unexpected benchmark input {name}")
    return np.loadtxt(path, delimiter=",")


def run(root, exercise_file=None):
    results = {}
    for seq in ("TUD-Campus", "TUD-Stadtmitte"):
        det, gt = [read(root, seq + "." + ext) for ext in ("det", "gt")]
        frames, labels = [], []
        for t in range(1, int(gt[:, 0].max()) + 1):
            boxes = det[det[:, 0] == t, 2:6].copy()
            boxes[:, 2:] += boxes[:, :2]
            frames.append(boxes.tolist())
            g = gt[gt[:, 0] == t, 1:6].copy()
            g[:, 3:] += g[:, 1:3]
            labels.append([[int(i), *box] for i, *box in g])
        results[seq] = {
            cls.__name__: assess(frames, labels, cls)[0]
            for cls in (PersonTracker, ActiveFirst)
        }
    combined = {}
    for cls in (PersonTracker, ActiveFirst):
        k = cls.__name__
        rows = [r[k] for r in results.values()]
        combined[k] = {
            key: sum(r[key] for r in rows) for key in rows[0] if key != "idf1"
        }
        c = combined[k]
        c["idf1"] = round(200 * c["idtp"] / (c["gt"] + c["pred"]), 2)
    results["combined"] = combined
    if exercise_file:
        clips = json.loads(exercise_file.read_text())
        returns = []
        for cls in (PersonTracker, ActiveFirst):
            rows = [exercise(c, cls) for c in clips]
            combined[cls.__name__].update(
                exercise_usable=sum(r["usable"] for r in rows),
                exercise_outputs=sum(len(r["returns"]) for r in rows),
            )
            returns.append([r["returns"] for r in rows])
        results["changed_clips"] = sum(a != b for a, b in zip(*returns, strict=True))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument(
        "--exercise", type=Path, help="Optional local Step 3.6 exercise.json trace"
    )
    args = p.parse_args()
    print(json.dumps(run(args.root, args.exercise), indent=2))
