"""Change assignment order only. Use the original spatial cost and lifecycle."""

from src.vision.person_tracker import PersonTracker
from scipy.optimize import linear_sum_assignment
import numpy as np


def assign(costs, missed, limit):
    available = list(range(costs.shape[1]))
    pairs = []
    for active in (True, False):
        rows = [i for i, n in enumerate(missed) if (n == 0) == active]
        if not rows or not available:
            continue
        ix, jx = linear_sum_assignment(costs[np.ix_(rows, available)])
        for i, j in zip(ix, jx):
            if costs[rows[i], available[j]] <= limit:
                pairs.append((rows[i], available[j]))
        used = {j for _, j in pairs}
        available = [j for j in available if j not in used]
    return pairs


class ActiveFirst(PersonTracker):
    def update(self, people):
        self.frame_index += 1
        obs = []
        for i, p in enumerate(people):
            p.update(
                track_id=None,
                track_state="unavailable",
                track_age=None,
                track_hits=None,
                track_confirmed=False,
            )
            box = self._validate_bbox(p.get("bbox"))
            if box is not None:
                obs.append((i, box))
        tracks = list(self.tracks.values())
        for tr in tracks:
            tr.age += 1
        matched = set()
        used = set()
        if tracks and obs:
            costs = np.array(
                [
                    [self._association_cost(self._predict_bbox(tr), b) for _, b in obs]
                    for tr in tracks
                ]
            )
            for i, j in assign(
                costs, [t.missed_frames for t in tracks], self.max_association_cost
            ):
                tr = tracks[i]
                k, box = obs[j]
                state = "recovered" if tr.missed_frames else "matched"
                self._update_track(tr, box)
                people[k].update(self._metadata(tr, state))
                matched.add(i)
                used.add(j)
        for j, (k, b) in enumerate(obs):
            if j not in used:
                people[k].update(self._metadata(self._create_track(b), "new"))
        for i, tr in enumerate(tracks):
            if i not in matched:
                tr.missed_frames += 1
                if tr.missed_frames > self.max_missed_frames:
                    del self.tracks[tr.track_id]
        return people
