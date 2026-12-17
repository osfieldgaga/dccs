# credits to Claude for this

import json
import os
from pathlib import Path

STATUSES = ("not_done", "done", "skipped", "failed")


def init_tracker(path, env, resolutions, encodings, frequencies):
    """Create the tracker JSON from the sweep params, or extend an existing one.
    Existing entries are never overwritten, so a restarted sweep keeps its history."""
    path = Path(path)
    data = json.loads(path.read_text()) if path.exists() else {}

    for res in resolutions:
        for enc in encodings:
            for freq in frequencies:
                (data.setdefault(env, {})
                     .setdefault(res, {})
                     .setdefault(enc, {})
                     .setdefault(str(freq), {"status": "not_done", "comment": ""}))

    _save(path, data)
    return data


def update_point(path, env, res, enc, freq, status, comment=""):
    """Set the status (and optional comment) of one data point."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}, got {status!r}")

    path = Path(path)
    data = json.loads(path.read_text())
    data[env][res][enc][str(freq)] = {"status": status, "comment": comment}
    _save(path, data)


def get_status(path, env, res, enc, freq):
    data = json.loads(Path(path).read_text())
    return data[env][res][enc][str(freq)]["status"]


def _save(path, data):
    # write to a temp file then swap, so Ctrl+C mid-write can't corrupt the tracker
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    os.replace(tmp, path)