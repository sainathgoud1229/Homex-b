"""Link separate observations without reusing local database keys."""
import re


def shared_code(value):
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("Invalid shared session ID")
    return value


def link_report(report, code=None):
    """Attach the join key to final reports and individually exported events."""
    shared = shared_code(code) or report["session_id"]
    report["shared_session_id"] = shared
    for track in report["tracks"]:
        for field in ("events", "slow_elbow_reviews"):
            for event in track.get(field, []):
                event["shared_session_id"] = shared
    return report
