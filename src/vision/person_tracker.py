"""Session-local multi-person tracking using spatial association."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass
class PersonTrack:

    track_id: int
    bbox: np.ndarray
    velocity: np.ndarray
    age: int = 1
    hits: int = 1
    missed_frames: int = 0


class PersonTracker:
    """Associate person observations across consecutive frames."""

    def __init__(
        self,
        max_missed_frames=15,
        max_center_distance=1.5,
        max_association_cost=0.85,
    ):

        if max_missed_frames < 0:
            raise ValueError("Invalid maximum missed frames.")

        if max_center_distance <= 0:
            raise ValueError("Invalid centre distance.")

        if not 0 < max_association_cost <= 1:
            raise ValueError("Invalid association cost.")

        self.max_missed_frames = max_missed_frames
        self.max_center_distance = max_center_distance
        self.max_association_cost = max_association_cost

        self.tracks = {}
        self.next_track_id = 1
        self.frame_index = 0

    @staticmethod
    def _validate_bbox(bbox):

        if bbox is None:
            return None

        try:
            box = np.asarray(bbox, dtype=float)
        except (TypeError, ValueError):
            return None

        if box.shape == (2, 2):
            box = box.reshape(4)

        if box.shape != (4,):
            return None

        if not np.all(np.isfinite(box)):
            return None

        x1, y1, x2, y2 = box

        if x2 <= x1 or y2 <= y1:
            return None

        return box

    @staticmethod
    def _center(box):

        return np.array([
            (box[0] + box[2]) / 2,
            (box[1] + box[3]) / 2,
        ])

    @staticmethod
    def _diagonal(box):

        return max(
            float(np.hypot(
                box[2] - box[0],
                box[3] - box[1],
            )),
            1.0,
        )

    @staticmethod
    def _iou(a, b):

        x1 = max(a[0], b[0])
        y1 = max(a[1], b[1])

        x2 = min(a[2], b[2])
        y2 = min(a[3], b[3])

        intersection = (
            max(0.0, x2 - x1)
            * max(0.0, y2 - y1)
        )

        area_a = (
            (a[2] - a[0])
            * (a[3] - a[1])
        )

        area_b = (
            (b[2] - b[0])
            * (b[3] - b[1])
        )

        union = area_a + area_b - intersection

        if union <= 0:
            return 0.0

        return float(intersection / union)

    def _predict_bbox(self, track):

        displacement = (
            track.velocity * (track.missed_frames + 1)
        )

        dx, dy = displacement

        return track.bbox + np.array([
            dx, dy, dx, dy,
        ])

    def _association_cost(self, predicted, observed):

        distance = np.linalg.norm(
            self._center(predicted)
            - self._center(observed)
        )

        scale = max(
            self._diagonal(predicted),
            self._diagonal(observed),
        )

        normalized_distance = float(distance / scale)

        if normalized_distance > self.max_center_distance:
            return 1e6

        overlap = self._iou(predicted, observed)

        distance_cost = min(
            normalized_distance / self.max_center_distance,
            1.0,
        )

        cost = (
            0.60 * (1.0 - overlap)
            + 0.40 * distance_cost
        )

        if cost > self.max_association_cost:
            return 1e6

        return float(cost)

    def _create_track(self, bbox):

        track_id = self.next_track_id

        self.next_track_id += 1

        track = PersonTrack(
            track_id=track_id,
            bbox=bbox.copy(),
            velocity=np.zeros(2, dtype=float),
        )

        self.tracks[track_id] = track

        return track

    def _update_track(self, track, bbox):

        elapsed_frames = track.missed_frames + 1

        displacement = (
            self._center(bbox)
            - self._center(track.bbox)
        ) / elapsed_frames

        track.velocity = (
            0.50 * track.velocity
            + 0.50 * displacement
        )

        track.bbox = bbox.copy()

        track.hits += 1
        track.missed_frames = 0

    def _metadata(self, track, state):

        return {
            "track_id": track.track_id,
            "track_state": state,
            "track_age": track.age,
            "track_hits": track.hits,
            "track_confirmed": track.hits >= 3,
        }

    def update_poses(self, people):
        """Advance one frame using only boxes supported by usable poses.

        Keep the original pose and quality information available for review.
        Excluded observations receive the normal unavailable tracking fields.
        """
        observations = []
        for person in people:
            status = (person.get("quality") or {}).get("quality_status")
            accepted = person.get("pose_available") and status in {"valid", "partial"}
            observations.append({"bbox": person.get("bbox") if accepted else None})

        self.update(observations)
        for person, observation in zip(people, observations, strict=True):
            observation.pop("bbox")
            person.update(observation)
        return people

    def update(self, people):
        """Assign track metadata to current person observations."""

        self.frame_index += 1

        observations = []

        for index, person in enumerate(people):

            person["track_id"] = None
            person["track_state"] = "unavailable"
            person["track_age"] = None
            person["track_hits"] = None
            person["track_confirmed"] = False

            bbox = self._validate_bbox(
                person.get("bbox")
            )

            if bbox is not None:
                observations.append((index, bbox))

        track_ids = list(self.tracks)

        for track in self.tracks.values():
            track.age += 1

        matched_tracks = set()
        matched_observations = set()

        if track_ids and observations:

            costs = np.full(
                (len(track_ids), len(observations)),
                1e6,
                dtype=float,
            )

            for row, track_id in enumerate(track_ids):

                track = self.tracks[track_id]

                predicted = self._predict_bbox(track)

                for column, (_, bbox) in enumerate(observations):

                    costs[row, column] = self._association_cost(
                        predicted,
                        bbox,
                    )

            rows, columns = linear_sum_assignment(costs)

            for row, column in zip(rows, columns):

                if costs[row, column] > self.max_association_cost:
                    continue

                track_id = track_ids[row]

                person_index, bbox = observations[column]

                track = self.tracks[track_id]

                was_missing = track.missed_frames > 0

                self._update_track(track, bbox)

                state = (
                    "recovered" if was_missing else "matched"
                )

                people[person_index].update(
                    self._metadata(track, state)
                )

                matched_tracks.add(track_id)
                matched_observations.add(column)

        for column, (person_index, bbox) in enumerate(observations):

            if column in matched_observations:
                continue

            track = self._create_track(bbox)

            people[person_index].update(
                self._metadata(track, "new")
            )

        for track_id in track_ids:

            if track_id not in matched_tracks:

                self.tracks[track_id].missed_frames += 1

        expired = [
            track_id
            for track_id, track in self.tracks.items()
            if track.missed_frames > self.max_missed_frames
        ]

        for track_id in expired:
            del self.tracks[track_id]

        return people

    def summary(self):

        return {
            "frame_index": self.frame_index,
            "active_tracks": sum(
                track.missed_frames == 0
                for track in self.tracks.values()
            ),
            "lost_tracks": sum(
                track.missed_frames > 0
                for track in self.tracks.values()
            ),
            "retained_tracks": len(self.tracks),
            "confirmed_tracks": sum(
                track.hits >= 3
                for track in self.tracks.values()
            ),
            "total_tracks_created": self.next_track_id - 1,
        }

    def reset(self):

        self.tracks.clear()
        self.next_track_id = 1
        self.frame_index = 0
