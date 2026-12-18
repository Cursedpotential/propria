"""Offline lexical routing smoke test, independent of host model selection."""

import re, json, yaml, pytest
from pathlib import Path
from geo import geo_code_search

root = Path(__file__).resolve().parents[1]
cases = json.loads((root / "tests/routes.json").read_text())


def words(s):
    return set(re.findall(r"[a-z]{4,}", s.lower()))


@pytest.mark.parametrize("case", cases, ids=[c["name"] for c in cases])
def test_route(case):
    routes = {}
    for path in root.rglob("SKILL.md"):
        _, header, body = path.read_text().split("---", 2)
        meta = yaml.safe_load(header)
        assert meta["name"] == path.parent.name
        routes[meta["name"]] = (
            len(words(case["prompt"]) & words(meta["description"])),
            body,
            path,
        )
    assert len(routes) == 6
    scores = sorted(routes, key=lambda k: routes[k][0], reverse=True)
    assert scores[0] == case["name"] and routes[scores[0]][0] > routes[scores[1]][0]
    _, body, path = routes[scores[0]]
    assert (
        case["operation"] in body
        and geo_code_search(operation=case["operation"])["operations"]
    )
    assert all((path.parent / p).is_file() for p in re.findall(r"\]\((.*?)\)", body))
