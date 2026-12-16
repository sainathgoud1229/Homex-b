"""Explicit session-local target-person selection."""


class TargetPersonSelector:
    """Maintain a selected tracking ID without automatic switching."""

    def __init__(self):

        self.selected_track_id = None

    @staticmethod
    def is_true(value):

        return str(value).strip().lower() in {
            "true", "1"
        }

    def select(self, track_id):

        if isinstance(track_id, bool):
            raise ValueError("Invalid track ID.")

        track_id = int(str(track_id))

        if track_id < 1:
            raise ValueError("Track ID must be positive.")

        self.selected_track_id = track_id

        return track_id

    def clear(self):

        self.selected_track_id = None

    def select_frame(self, people):

        result = {
            "selected_track_id": self.selected_track_id,
            "target_status": "target_not_selected",
            "target_observed": False,
            "analysis_available": False,
            "observation": None,
        }

        if self.selected_track_id is None:
            return result

        matches = []

        for person in people:

            track_id = person.get("track_id")

            if track_id is None or track_id == "":
                continue

            if int(track_id) == self.selected_track_id:
                matches.append(person)

        if len(matches) > 1:
            raise ValueError(
                "Duplicate target ID within frame."
            )

        if not matches:

            result["target_status"] = (
                "target_tracking_unavailable"
            )

            return result

        target = matches[0]

        result["target_observed"] = True
        result["observation"] = target

        if not self.is_true(
            target.get("track_confirmed", False)
        ):

            result["target_status"] = (
                "target_track_unconfirmed"
            )

            return result

        if not self.is_true(
            target.get("pose_available", False)
        ):

            result["target_status"] = (
                "target_pose_unavailable"
            )

            return result

        quality = target.get("quality_status")

        if quality is None:

            quality = target.get(
                "quality", {}
            ).get("quality_status")

        if quality not in {"valid", "partial"}:

            result["target_status"] = (
                "target_pose_requires_review"
            )

            return result

        result["target_status"] = (
            "target_observation_available"
        )

        result["analysis_available"] = True

        return result

    def filter_landmarks(self, records):

        if self.selected_track_id is None:
            return []

        selected = []

        for row in records:

            track_id = row.get("track_id")

            if track_id is None or track_id == "":
                continue

            if int(track_id) == self.selected_track_id:

                selected.append(dict(row))

        return selected
