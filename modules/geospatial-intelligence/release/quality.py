from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo
from typing import Literal
from pydantic import Field
from registry import Model, Num, Positive, Nonnegative, Sample, Text, operation

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def instant(raw):
    match = re.fullmatch(
        r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
        raw,
    )
    if not match or raw.endswith("-00:00"):
        raise ValueError(
            "Use an explicit known offset or Z, ISO seconds and at most nine fractional digits"
        )
    wall, fraction, offset = match.groups()
    dt = datetime.fromisoformat(wall + offset).astimezone(timezone.utc)
    delta = dt - EPOCH
    frac = fraction or ""
    return (
        (delta.days * 86400 + delta.seconds) * 10**9 + int(frac.ljust(9, "0")),
        dt,
        len(frac),
    )


class Times(Model):
    a: str
    b: str
    zone: Text = "UTC"


class Comparison(Model):
    elapsed_ns: int
    same_utc_minute: bool
    local: list[str]
    fractional_digits: list[int]


@operation(dict(a="2024-01-01T00:00:59.9Z", b="2024-01-01T00:01:00.1Z"))
def clock(x: Times) -> Comparison:
    """Compare offset-bearing times as signed nanoseconds and literal UTC minute bins. Local display includes offset."""
    a, b = instant(x.a), instant(x.b)
    zone = ZoneInfo(x.zone)

    def local(t):
        dt = t[1].astimezone(zone)
        s = dt.isoformat()
        return s[:19] + (("." + f"{t[0] % 10**9:09d}"[: t[2]]) if t[2] else "") + s[19:]

    return Comparison(
        elapsed_ns=b[0] - a[0],
        same_utc_minute=a[0] // 60000000000 == b[0] // 60000000000,
        local=[local(a), local(b)],
        fractional_digits=[a[2], b[2]],
    )


class Motion(Model):
    distance_m: Nonnegative
    elapsed_s: Num
    accuracy_m: tuple[Nonnegative | None, Nonnegative | None]
    elapsed_error_s: Nonnegative
    max_kmh: Positive


class Consistency(Model):
    status: Literal["unassessable", "ambiguous", "compatible", "incompatible"]
    reason: str
    lower_kmh: float | None = None
    upper_kmh: float | None = None


@operation(
    dict(
        distance_m=400, elapsed_s=1, accuracy_m=[25, 25], elapsed_error_s=0, max_kmh=140
    )
)
def kinematics(x: Motion) -> Consistency:
    """Compare a displacement with an explicit speed limit assuming bounded endpoint and elapsed-time errors."""
    if x.elapsed_s <= 0 or None in x.accuracy_m:
        return Consistency(
            status="unassessable",
            reason="Require positive elapsed time and both endpoint error bounds",
        )
    if x.elapsed_s <= x.elapsed_error_s:
        return Consistency(
            status="ambiguous", reason="Time uncertainty permits a tie or reversal"
        )
    error = sum(x.accuracy_m)
    lo = max(0, x.distance_m - error) * 3.6 / (x.elapsed_s + x.elapsed_error_s)
    hi = (x.distance_m + error) * 3.6 / (x.elapsed_s - x.elapsed_error_s)
    if lo > x.max_kmh:
        status, reason = "incompatible", "Lower bound exceeds limit"
    elif hi <= x.max_kmh:
        status, reason = "compatible", "Entire speed range within limit"
    else:
        status, reason = "ambiguous", "Speed interval straddles limit"
    return Consistency(status=status, reason=reason, lower_kmh=lo, upper_kmh=hi)


class Three(Model):
    points: tuple[Sample | None, Sample | None, Sample | None]
    leg_m: Positive = 500
    return_m: Nonnegative = 200
    window_s: Positive = 1200


class Pattern(Model):
    status: Literal["return_pattern", "below_threshold", "unassessable"]
    distances_m: list[float]
    interpretation: str = (
        "Geometry only. Motion and measurement error can both produce this pattern."
    )


@operation(dict(points=[[0, 0, 0], [0.00539, 0, 300], [0, 0, 600]]), "pyproj")
def return_pattern(x: Three) -> Pattern:
    """Describe an ordered out-and-back triple [longitude, latitude, seconds]. No source attribution."""
    from pyproj import Geod

    a, b, c = x.points
    if None in x.points or not a[2] < b[2] < c[2]:
        return Pattern(status="unassessable", distances_m=[])
    g = Geod(ellps="WGS84")
    d = [g.inv(*u[:2], *v[:2])[2] for u, v in [(a, b), (b, c), (a, c)]]
    match = min(d[:2]) >= x.leg_m and d[2] <= x.return_m and c[2] - a[2] <= x.window_s
    return Pattern(
        status="return_pattern" if match else "below_threshold", distances_m=d
    )


class ClusterInput(Model):
    points: list[Sample] = Field(min_length=1, max_length=3000)
    radius_m: Positive = 50
    min_samples: int = Field(default=3, ge=1, strict=True)
    gap_s: Positive


class Cluster(Model):
    indices: list[int]
    first_s: float
    last_s: float
    span_s: float
    sample_count: int
    episodes: int
    supported_s: float
    continuous_s: None = None
    bounds_deg: tuple[float, float, float, float]


class Clusters(Model):
    clusters: list[Cluster]
    noise_indices: list[int]
    earth_radius_m: float = 6371008.8
    support_rule: str = "Only consecutive input observations in time order within the same cluster and gap limit contribute. Coverage interpolates between samples."


@operation(
    dict(points=[[0, 0, t] for t in (0, 60, 120, 86400, 86460, 86520)], gap_s=60),
    "scikit-learn",
)
def episodes(x: ClusterInput) -> Clusters:
    """Spatial haversine DBSCAN then gap-limited episodes. Triples are longitude, latitude, seconds. Span is not dwell."""
    import numpy as np
    from sklearn.cluster import DBSCAN

    coords = np.asarray(x.points)
    labels = DBSCAN(
        eps=x.radius_m / 6371008.8,
        min_samples=x.min_samples,
        metric="haversine",
        algorithm="ball_tree",
    ).fit_predict(np.radians(coords[:, [1, 0]]))
    groups = {}
    last = None
    for i in sorted(range(len(labels)), key=lambda i: x.points[i][2]):
        k = int(labels[i])
        t = x.points[i][2]
        if k >= 0:
            g = groups.setdefault(
                k, dict(indices=[], episodes=0, supported_s=0, first_s=t)
            )
            if last == k and t - g["last_s"] <= x.gap_s:
                g["supported_s"] += t - g["last_s"]
            else:
                g["episodes"] += 1
            g["indices"].append(i)
            g["last_s"] = t
        last = k
    result = []
    for g in groups.values():
        xy = coords[g["indices"], :2]
        result.append(
            Cluster(
                **g,
                span_s=g["last_s"] - g["first_s"],
                sample_count=len(xy),
                bounds_deg=(*xy.min(0), *xy.max(0)),
            )
        )
    return Clusters(clusters=result, noise_indices=np.where(labels == -1)[0].tolist())


class Interval(Model):
    id: Text
    start_s: Num
    end_s: Num
    kind: Literal["observed", "inferred"]


class Intervals(Model):
    intervals: list[Interval]


class Total(Model):
    ids: list[str]
    row_s: float
    union_s: float


class Totals(Model):
    observed: Total
    inferred: Total


@operation(
    dict(
        intervals=[
            dict(id=i, start_s=0, end_s=1800, kind="observed") for i in ("a", "b")
        ]
    )
)
def coverage(x: Intervals) -> Totals:
    """Sum row durations and union half-open intervals per evidence class. IDs are distinct export occurrences."""
    if len(set(i.id for i in x.intervals)) != len(x.intervals):
        raise ValueError("Provide unique occurrence IDs even for copied exports")

    def total(kind):
        rows = [i for i in x.intervals if i.kind == kind]
        end = None
        union = 0
        for i in sorted(rows, key=lambda i: i.start_s):
            if i.end_s < i.start_s:
                raise ValueError("Reversed interval")
            start = i.start_s if end is None else max(end, i.start_s)
            union += max(0, i.end_s - start)
            end = max(start, i.end_s)
        return Total(
            ids=[i.id for i in rows],
            row_s=sum(i.end_s - i.start_s for i in rows),
            union_s=union,
        )

    return Totals(observed=total("observed"), inferred=total("inferred"))
