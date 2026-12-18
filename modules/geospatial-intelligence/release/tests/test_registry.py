import jsonschema, pytest
from geo import geo_code_search, geo_code_execute
from spatial import DEMO


@pytest.mark.parametrize(
    "spec", geo_code_search()["operations"], ids=lambda s: s["name"]
)
def test_example(spec):
    assert spec["available"]
    jsonschema.validate(spec["example"]["arguments"], spec["input_schema"])
    r = geo_code_execute(**spec["example"])
    assert r["ok"], r
    jsonschema.validate(r["result"], spec["output_schema"])
    if spec["name"] == "explain_demo":
        assert r["result"]["signed_ns"] == -200000000
        assert "IndexScan" in str(r["result"]["plan"])


def test_lineage():
    def record(i, **fields):
        return dict(DEMO, ordinal=i, fields={**DEMO["fields"], **fields})

    first = record(0, id=None)
    first_id = geo_code_execute(operation="reconcile", arguments={"records": [first]})[
        "result"
    ]["occurrences"][0]["id"]
    rows = [
        first,
        dict(first, locator="b/example.json"),
        dict(first, ordinal=2, duplicate_of=first_id),
        record(3, lat=92),
        record(4, time="bad"),
        record(5, end="2019-01-01T00:00:00Z"),
        record(6, path=[]),
        dict(DEMO, ordinal=7, fields={"kind": "other"}),
        record(8, time="2020-01-01T00:00:00.122999999Z"),
        record(9, lat=None),
    ]
    out = geo_code_execute(operation="load_demo", arguments={"records": rows})["result"]
    l = out["ledger"]
    assert out["by_status"] == dict(accepted=3, duplicate=1, unsupported=1, rejected=5)
    assert l["raw"] == out["loaded"] == l["total"] == 10
    assert [o["source"]["ordinal"] for o in l["occurrences"]] == [
        0,
        0,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
    ]
    assert l["chronological_ids"] == [l["occurrences"][i]["id"] for i in [8, 0, 1]]
    assert l["occurrences"][0]["source"]["fields"] == first["fields"]
    assert not geo_code_execute(
        operation="reconcile", arguments={"records": [first, first]}
    )["ok"]


def test_composition():
    r = geo_code_execute(
        code="p=geo.project(point=vars.xy,target_epsg=3857)\ng=geo.ndvi(red=vars.red,nir=0.6)\n[p.xy,g.ndvi]",
        vars={"xy": [0, 0], "red": 0.2},
    )
    assert r["ok"] and len(r["steps"]) == 2 and r["result"][1] == pytest.approx(0.5)
    for code in [
        "pass",
        "import os",
        "vars.__class__",
        "geo.unknown()",
        "geo.ndvi(red=0,nir=0).__class__",
    ]:
        assert not geo_code_execute(code=code)["ok"]


def test_geometry():
    def result(op, **kwargs):
        return geo_code_execute(operation=op, arguments=kwargs)["result"]

    assert result("ndvi", nir=0, red=0)["ndvi"] is None
    assert not result("validate", wkt="POLYGON ((0 0,2 2,0 2,2 0,0 0))")["valid"]
    assert result("project", point=[1, 0], target_epsg=3857)["xy"][0] == pytest.approx(
        111319.49
    )
    args = dict(source_id="a", points=[[179, 0], [-179, 0]], tolerance_deg=0.01)
    assert not geo_code_execute(operation="simplify", arguments=args)["ok"]
    args["points"] = [[0, 0], [0.1, 0], [1, 0]]
    assert result("simplify", **args)["vertices"] == 2
