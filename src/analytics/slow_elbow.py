"""Experimental bilateral elbow review. Never add inferred samples to coverage."""
from statistics import mean, median
from uuid import NAMESPACE_URL, uuid5


def slow_elbow_reviews(regions, session, tid, fps):
    """Seekable high-low-high intervals, separate from continuous event metrics.

    Use actual timestamps for live sessions. Require observed, sustained phases on
    both elbows. Missing frames can separate phases but cannot support them.
    """
    live = fps is None
    if not live and fps < 10:
        return []
    right = {i: -y for i, _, _, y in regions.get("right_elbow", ())}
    rows = [(i, t, -y, right[i]) for i, t, _, y in regions.get("left_elbow", ())
            if i in right]
    blocks, phases, streak, output = [], [], [], []
    previous = None
    for pos, (i, t, left, other) in enumerate(rows):
        stalled = live and pos > 0 and t - rows[pos-1][1] > .25
        if previous is not None and (i != previous + 1 or stalled):
            streak.clear()
            if live or (i - previous - 1) / fps > .15:
                blocks.append(phases)
                phases = []
        previous = i
        # Elevation in projected shoulder widths, positive above shoulders.
        phase = 1 if min(left, other) >= .20 else -1 if max(left, other) <= -.20 else 0
        if not phase or (streak and streak[-1][0] != phase):
            streak.clear()
        if not phase:
            continue
        streak.append((phase, pos))
        if (live and len(streak) < 3) or t - rows[streak[0][1]][1] < .20:
            continue
        if not phases or phases[-1][0] != phase:
            phases.append([phase, streak[0][1], pos])
        else:
            if pos - streak[0][1] > phases[-1][2] - phases[-1][1]:
                phases[-1] = [phase, streak[0][1], pos]

    # Center each sustained phase on its strongest local median.
    def anchor(p):
        sign, start, end = p
        radius = min((end-start)//2, 1 if live else max(1, round(.08 * fps)))
        def score(j):
            return median(sign * mean(row[2:]) for row in rows[j-radius:j+radius+1])
        return max(range(start + radius, end - radius + 1), key=score)

    def emit(chain):
        if len(chain) < 3:
            return
        first, last = chain[0], chain[-1]
        start, stop = rows[first], rows[last]
        count = len(chain) - 1
        duration = stop[1] - start[1]
        missing = stop[0] - start[0] + 1 - (last - first + 1)
        key = f"{session}/{tid}/slow-elbows-v1/{start[0]}/{stop[0]}"
        output.append(dict(
            event_id=str(uuid5(NAMESPACE_URL, key)), track_id=tid, session_id=session,
            method="bilateral_elbow_height_v1", body_region="both_elbows",
            movement_description="Possible slow raising and lowering of both elbows",
            start_seconds=start[1], end_seconds=stop[1], duration_seconds=duration,
            peak_seconds=[rows[j][1] for j in chain], cycle_count=count,
            frequency_hz=count / duration, missing_frames=missing,
            confidence_label="Low", review_required=True, review_status="pending",
            observability_status="gaps within interval" if missing else ("sampled live frames" if live else "continuous observations"),
        ))

    # Split before computing any periods across long gaps.
    for phases in blocks + [phases]:
        chain = []
        previous_period = None
        for j in range(2, len(phases)):
            if phases[j][0] != 1:
                continue
            a, b, c = map(anchor, phases[j-2:j+1])
            period = rows[c][1] - rows[a][1]
            support = (c - a + 1) / (rows[c][0] - rows[a][0] + 1)
            valid = (2.0 < period <= 10 and support >= .85
                     and .15 <= (rows[b][1] - rows[a][1]) / period <= .85)
            if not valid or (chain and max(period, previous_period) > 1.35 * min(period, previous_period)):
                emit(chain)
                chain = []
            if valid:
                if not chain:
                    chain.append(a)
                chain.append(c)
                previous_period = period
        emit(chain)
    return output
