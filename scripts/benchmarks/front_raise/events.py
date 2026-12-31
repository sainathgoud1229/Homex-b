"""One-to-one event matching on a common clock, in seconds."""

import math


def counts(ref, pred, tol=0.50):
    refs = sorted(ref)
    times = sorted(pred)
    if not all(math.isfinite(x) and x >= 0 for x in [*refs, *times, tol]):
        raise ValueError("Check timestamps")
    tp = k = 0
    for r in refs:
        while k < len(times) and times[k] < r - tol:
            k += 1
        if k < len(times) and times[k] <= r + tol:
            tp += 1
            k += 1
    return dict(
        tp=tp,
        fp=len(times) - tp,
        fn=len(refs) - tp,
        absolute_error=abs(len(times) - len(refs)),
    )


def metrics(rows):
    if not rows:
        raise ValueError("No clips")
    tp, fp, fn, err = [
        sum(r[key] for r in rows) for key in ["tp", "fp", "fn", "absolute_error"]
    ]

    def ratio(n, d):
        return round(n / d, 5) if d else None

    return dict(
        clips=len(rows),
        references=tp + fn,
        predicted=tp + fp,
        tp=tp,
        fp=fp,
        fn=fn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        count_mae=ratio(err, len(rows)),
    )
