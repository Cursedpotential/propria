"""Run with the original supplement scripts directory on PYTHONPATH."""

import google_timeline_to_surreal as original
from datetime import datetime, timezone
from math import degrees


def run(pairs):
    rows = [
        original.Ping(
            datetime.fromtimestamp(t, timezone.utc),
            degrees(x / original.EARTH_RADIUS_M),
            0,
            "synthetic",
            25,
        )
        for t, x in pairs
    ]
    return original.detect_dual_devices_and_split_tracks(rows, [])


a, tracks = run([(0, 0), (300, 600), (600, 0)])
print("B", a, tracks)
assert a[0]["confidence"] == 0.92 and a[0]["implied_speed_kmh"] == 7.2
for dt in (1, 0, -1):
    a, tracks = run([(0, 0), (dt, 400)])
    print(
        "C",
        dt,
        a,
        tracks,
        "adjusted speed with floor",
        (400 - 1.5 * 50) * 3.6 / max(1, dt),
    )
    assert not a and list(tracks.values()) == [2]
