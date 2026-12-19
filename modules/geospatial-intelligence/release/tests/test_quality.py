from geo import geo_code_execute as execute
import pytest


def call(op, **args):
    response = execute(operation=op, arguments=args)
    assert response["ok"], response
    return response["result"]


def test_episodes():
    points = [[0, 0, t] for t in [86520, 0, 60, 120, 86400, 86460, 0]]
    r = call("episodes", points=points, gap_s=60, min_samples=3, radius_m=10)
    c = r["clusters"][0]
    assert (c["span_s"], c["supported_s"], c["sample_count"], c["episodes"]) == (
        86520,
        240,
        7,
        2,
    )
    assert c["continuous_s"] is None
    assert (
        call("episodes", points=[[0, 0, 0], [0, 0, 3600]], gap_s=30, min_samples=2)[
            "clusters"
        ][0]["supported_s"]
        == 0
    )


def test_return():
    assert (
        call("return_pattern", points=[[0, 0, 0], [0.00539, 0, 300], [0, 0, 600]])[
            "status"
        ]
        == "return_pattern"
    )
    assert (
        call("return_pattern", points=[[0, 0, 0], [0.00001, 0, 1], [0, 0, 2]])["status"]
        == "below_threshold"
    )
    assert (
        call("return_pattern", points=[[0, 0, 0], None, [0, 0, 2]])["status"]
        == "unassessable"
    )


@pytest.mark.parametrize(
    "dt,error,precision,status",
    [
        (1, 25, 0, "incompatible"),
        (0, 25, 0, "unassessable"),
        (-1, 25, 0, "unassessable"),
        (1, None, 0, "unassessable"),
        (1, 25, 1, "ambiguous"),
        (30, 25, 0, "compatible"),
    ],
)
def test_speed(dt, error, precision, status):
    r = call(
        "kinematics",
        distance_m=400,
        elapsed_s=dt,
        accuracy_m=[error, error],
        elapsed_error_s=precision,
        max_kmh=140,
    )
    assert r["status"] == status and r["reason"]


def test_bins():
    a = "2020-01-01T00:00:59.900000000Z"
    b = "2020-01-01T00:01:00.1Z"
    r = call("clock", a=a, b=b)
    assert not r["same_utc_minute"] and r["elapsed_ns"] == 200000000
    assert call("clock", a=b, b=a)["elapsed_ns"] == -200000000
    assert call("clock", a=a, b=a)["elapsed_ns"] == 0
    assert (
        call(
            "clock",
            a="2024-11-03T01:30:00-04:00",
            b="2024-11-03T01:30:00-05:00",
            zone="America/New_York",
        )["elapsed_ns"]
        == 3600000000000
    )
    assert not execute(operation="clock", arguments=dict(a=a[:-1], b=b))["ok"]


def test_union():
    rows = [
        dict(id=i, start_s=0, end_s=1800, kind=k)
        for i, k in zip("abc", ["observed", "observed", "inferred"])
    ]
    r = call("coverage", intervals=rows)
    assert r["observed"] == dict(row_s=3600, union_s=1800, ids=["a", "b"])
    assert r["inferred"]["row_s"] == 1800
    assert not execute(
        operation="coverage", arguments={"intervals": [rows[0], rows[0]]}
    )["ok"]
