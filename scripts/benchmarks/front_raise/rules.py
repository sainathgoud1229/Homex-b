from math import acos, degrees, dist, isfinite


def elevation(shoulder, elbow, hip):
    """Projected angle at the shoulder. Require all three observed points."""
    if any(p is None or not all(map(isfinite, p)) for p in (shoulder, elbow, hip)):
        return None
    u, v = dist(shoulder, elbow), dist(shoulder, hip)
    if min(u, v) < 5:
        return None
    dot = sum((a - b) * (c - b) for a, b, c in zip(elbow, shoulder, hip))
    return degrees(acos(max(-1, min(1, dot / (u * v)))))


def cycles(samples, hz, ceiling=105, gap=0):
    phase = prev = low = high = last = None
    for i, t, value in samples:
        if value is None:
            continue
        if last is not None and i != last + 1:
            prev = None  # require consecutive observed samples at each extreme
            if (i - last - 1) / hz > gap:
                phase = low = high = None
        last = i
        current = "low" if value <= 50 else "high" if value >= ceiling else None
        if current and current == prev and current != phase:
            edge = (i - 1) / hz
            if current == "high":
                high = edge if phase == "low" else None
            else:
                if (
                    high is not None
                    and low is not None
                    and min(high - low, edge - high) >= 0.25
                    and edge - low <= 6
                ):
                    yield low, high, edge
                low, high = edge, None
            phase = current
        prev = current


def rest(samples, hz, edge):
    """First pair at or below 30 degrees within 0.8s, never crossing a gap."""
    start = round(edge * hz)
    for i in range(start, start + int(0.8 * hz)):
        a, b = samples.get(i), samples.get(i + 1)
        if a is None or b is None or max(a, b) > 50:
            break
        if max(a, b) <= 30:
            return i / hz
    return None


def bilateral(points):
    # Both arms must independently qualify for each phase. A disagreement is neutral.
    angles = [
        elevation(
            *(points.get(side + "_" + part) for part in ("shoulder", "wrist", "hip"))
        )
        for side in ("left", "right")
    ]
    if None in angles:
        return None
    if min(angles) >= 90:
        return min(angles)
    if max(angles) <= 50:
        return max(angles)
    return 70.0


def detect(blocks, hz, field):
    ends = []
    for block in blocks:
        samples = [(r[0], r[0] / hz, r[field]) for r in block]
        values = {i: a for i, t, a in samples}
        for _, _, edge in cycles(samples, hz, 90, 0.25):
            end = rest(values, hz, edge)
            if end is not None:
                ends.append(end)
    return ends
