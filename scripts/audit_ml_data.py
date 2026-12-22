"""Read-only baseline and full-frame inventory. Redirect JSON to private storage."""
from pathlib import Path
from collections import Counter
import hashlib, json, subprocess, platform, sys
import cv2
import numpy as np


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(path, by_frame):
    result = dict(file=path.as_posix(), sha256=sha(path), decoded=0)
    if not path.stat().st_size:
        return dict(result, status="empty")
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            return dict(result, status="unreadable")
        fps = cap.get(cv2.CAP_PROP_FPS)
        reported = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        seen, levels, detail = set(), [], []
        previous = None
        same = 0
        overlaps = Counter()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h,w = frame.shape[:2]
            key = (w,h,hashlib.blake2b(memoryview(frame),digest_size=16).digest())
            if key == previous:
                same += 1
            previous = key
            if key not in seen:
                overlaps.update(by_frame.get(key, set()))
                by_frame.setdefault(key,set()).add(result["file"])
                seen.add(key)
            gray = cv2.cvtColor(cv2.resize(frame,(160,90),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
            levels.append(float(gray.mean()))
            detail.append(float(cv2.Laplacian(gray,cv2.CV_32F).var()))
        n = len(levels)
        if not n:
            return dict(result,status="unreadable")
        return dict(result, status="decoded" if reported==n and 0<fps<1000 else "review",
                    decoded=n, reported=reported, size=[w,h], fps=fps if np.isfinite(fps) else None,
                    repeated_frames=n-len(seen), adjacent_repeats=same,
                    shared_unique_frames=dict(overlaps),
                    mean_luma_p10_p50_p90=np.percentile(levels,[10,50,90]).round(2).tolist(),
                    detail_median=round(float(np.median(detail)),2))
    finally:
        cap.release()


def compare_prefix(first, second, limit=90):
    """Screen aligned prefixes for transcodes. Visual confirmation still required."""
    a,b = cv2.VideoCapture(str(first)),cv2.VideoCapture(str(second))
    diffs = []
    try:
        for i in range(limit):
            if not (a.grab() and b.grab()):
                break
            if i % 10:
                continue
            ok,x = a.retrieve()
            ok2,y = b.retrieve()
            if not ok or not ok2:
                break
            def thumb(frame):
                return cv2.resize(frame,(64,36),interpolation=cv2.INTER_AREA).astype(np.float32)
            diffs.append(float(np.abs(thumb(x)-thumb(y)).mean()))
    finally:
        a.release()
        b.release()
    return {"samples":len(diffs),"mean_pixel_difference":round(float(np.mean(diffs)),3) if diffs else None}


def main():
    by_frame = {}
    files = sorted(p for p in Path("data").rglob("*") if p.is_file()
                   and p.suffix.lower() in {".mp4",".webm",".avi",".mov",".mkv"})
    if not files:
        raise SystemExit("No recordings under data/")
    def git(*args):
        return subprocess.check_output(["git","--no-optional-locks",*args],text=True).strip()
    sources = sorted(p for root in ("src","backend/app","frontend/src") for p in Path(root).rglob("*")
                     if p.suffix in {".py",".tsx",".ts",".css"} and p.is_file())
    report = dict(head=git("rev-parse","HEAD"), changes=git("status","--short"),
                  python=platform.python_version(),opencv=cv2.__version__,numpy=np.__version__,
                  models={p.name:sha(p) for p in sorted(Path("models").glob("*.onnx"))},
                  source_sha256={p.as_posix():sha(p) for p in sources},videos=[])
    for p in files:
        print("Checking",p.name,file=sys.stderr,flush=True)
        report["videos"].append(inspect(p,by_frame))
    report["source_digest"] = hashlib.sha256(json.dumps(report["source_sha256"],sort_keys=True).encode()).hexdigest()
    report["prefix_screen"] = []
    for i, a in enumerate(report["videos"]):
        for b in report["videos"][:i]:
            if a["decoded"] and b["decoded"] and a["size"]==b["size"]:
                report["prefix_screen"].append([a["file"],b["file"],compare_prefix(a["file"],b["file"])])
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
