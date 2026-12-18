"""Extract observation-aware image and body-relative movement features."""

from collections import defaultdict
import math


class MovementFeatureExtractor:
    """Calculate movement without crossing trajectory gaps."""

    def __init__(self, fps, min_shoulder_width=10.0):

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid source FPS.")

        if (
            not math.isfinite(min_shoulder_width)
            or min_shoulder_width <= 0
        ):
            raise ValueError("Invalid shoulder width.")

        self.fps = fps
        self.max_time_gap = 1.5 / fps
        self.min_shoulder_width = min_shoulder_width

    def extract(self, records):

        groups = defaultdict(list)
        frame_landmarks = defaultdict(dict)
        seen = set()
        session_ids = set()

        # Prepare and validate retained observations.

        for record in records:

            row = dict(record)

            # Track numbers restart in each session. Legacy batches may
            # omit session IDs only when every row omits them.
            session = row.get("session_id")
            if "session_id" in row and (session is None or not str(session).strip()):
                raise ValueError("Empty session ID")
            session_ids.add(str(session) if session is not None else None)
            if len(session_ids) > 1:
                raise ValueError("Mixed sessions in movement features")

            row["frame_index"] = int(row["frame_index"])
            row["track_id"] = int(row["track_id"])
            row["timestamp_seconds"] = float(
                row["timestamp_seconds"]
            )
            row["x"] = float(row["x"])
            row["y"] = float(row["y"])

            if not all(
                math.isfinite(row[field])
                for field in [
                    "x",
                    "y",
                    "timestamp_seconds",
                ]
            ):
                raise ValueError(
                    "Non-finite segmented observation."
                )

            key = (
                row["track_id"],
                row["frame_index"],
                row["landmark_name"],
            )

            if key in seen:
                raise ValueError(
                    f"Duplicate observation: {key}"
                )

            seen.add(key)

            groups[row["segment_id"]].append(row)

            frame_key = (
                row["track_id"],
                row["frame_index"],
            )

            frame_landmarks[frame_key][
                row["landmark_name"]
            ] = row

        # Calculate a same-frame body reference.

        references = {}

        for key, landmarks in frame_landmarks.items():

            left = landmarks.get("left_shoulder")
            right = landmarks.get("right_shoulder")

            if left is None or right is None:
                continue

            if abs(
                left["timestamp_seconds"]
                - right["timestamp_seconds"]
            ) > 1e-6:
                continue

            width = math.hypot(
                right["x"] - left["x"],
                right["y"] - left["y"],
            )

            if width < self.min_shoulder_width:
                continue

            references[key] = {
                "center_x": (
                    left["x"] + right["x"]
                ) / 2,
                "center_y": (
                    left["y"] + right["y"]
                ) / 2,
                "shoulder_width": width,
                "timestamp_seconds": (
                    left["timestamp_seconds"]
                ),
            }

        output = []

        # Calculate movement independently per segment.

        for segment_id, rows in sorted(groups.items()):

            rows.sort(
                key=lambda row: row["frame_index"]
            )

            if len({
                row["track_id"] for row in rows
            }) != 1:
                raise ValueError("Mixed track IDs.")

            if len({
                row["landmark_name"] for row in rows
            }) != 1:
                raise ValueError("Mixed landmarks.")

            previous = None

            for row in rows:

                result = {
                    **row,
                    "delta_time_seconds": None,
                    "delta_x_pixels": None,
                    "delta_y_pixels": None,
                    "displacement_pixels": None,
                    "velocity_x_pixels_per_second": None,
                    "velocity_y_pixels_per_second": None,
                    "speed_pixels_per_second": None,
                    "movement_available": False,
                    "body_reference_available": False,
                    "shoulder_width_pixels": None,
                    "normalized_x": None,
                    "normalized_y": None,
                    "normalized_displacement": None,
                    "normalized_speed_per_second": None,
                    "normalized_movement_available": False,
                }

                key = (
                    row["track_id"],
                    row["frame_index"],
                )

                reference = references.get(key)

                if (
                    reference is not None
                    and abs(
                        row["timestamp_seconds"]
                        - reference["timestamp_seconds"]
                    ) <= 1e-6
                ):

                    width = reference["shoulder_width"]

                    result["body_reference_available"] = True

                    result["shoulder_width_pixels"] = width

                    result["normalized_x"] = (
                        row["x"] - reference["center_x"]
                    ) / width

                    result["normalized_y"] = (
                        row["y"] - reference["center_y"]
                    ) / width

                if previous is not None:

                    frame_gap = (
                        row["frame_index"]
                        - previous["frame_index"]
                    )

                    dt = (
                        row["timestamp_seconds"]
                        - previous["timestamp_seconds"]
                    )

                    if not (
                        frame_gap == 1
                        and 0 < dt <= self.max_time_gap
                    ):
                        raise ValueError(
                            f"Discontinuous segment: {segment_id}"
                        )

                    dx = row["x"] - previous["x"]
                    dy = row["y"] - previous["y"]

                    displacement = math.hypot(dx, dy)

                    result.update({
                        "delta_time_seconds": dt,
                        "delta_x_pixels": dx,
                        "delta_y_pixels": dy,
                        "displacement_pixels": displacement,
                        "velocity_x_pixels_per_second": dx / dt,
                        "velocity_y_pixels_per_second": dy / dt,
                        "speed_pixels_per_second": (
                            displacement / dt
                        ),
                        "movement_available": True,
                    })

                    if (
                        result["body_reference_available"]
                        and previous["body_reference_available"]
                    ):

                        ndx = (
                            result["normalized_x"]
                            - previous["normalized_x"]
                        )

                        ndy = (
                            result["normalized_y"]
                            - previous["normalized_y"]
                        )

                        nd = math.hypot(ndx, ndy)

                        result.update({
                            "normalized_displacement": nd,
                            "normalized_speed_per_second": nd / dt,
                            "normalized_movement_available": True,
                        })

                output.append(result)

                previous = result

        summary = {
            "input_records": len(seen),
            "output_records": len(output),
            "trajectory_segments": len(groups),
            "image_movement_available": sum(
                row["movement_available"]
                for row in output
            ),
            "image_movement_unavailable": sum(
                not row["movement_available"]
                for row in output
            ),
            "body_reference_available": sum(
                row["body_reference_available"]
                for row in output
            ),
            "normalized_movement_available": sum(
                row["normalized_movement_available"]
                for row in output
            ),
            "normalized_movement_unavailable": sum(
                not row["normalized_movement_available"]
                for row in output
            ),
            "source_fps": self.fps,
            "minimum_shoulder_width_pixels": (
                self.min_shoulder_width
            ),
            "method": "body_relative_movement_v1",
        }

        return output, summary
