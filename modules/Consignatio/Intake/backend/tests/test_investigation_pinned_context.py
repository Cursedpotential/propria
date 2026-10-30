"""Focused, no-provider verification for current Brain/Taro normalized-context adapters."""
import asyncio
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import pytest

MODULES = Path(__file__).resolve().parents[1] / "src" / "casebible_index" / "investigation"


def load(name):
    spec = importlib.util.spec_from_file_location(name, MODULES / (name + ".py"))
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


taro = load("taro")
graph = load("graph")
brain = load("brain")


class DummyStore:
    def __init__(self, records=(), source=True, generation=True):
        self.records = list(records)
        self.source_exists, self.generation_exists = source, generation
        self.calls = []

    async def get_source(self, *args):
        self.calls.append(("source", args))
        return None if not self.source_exists else {
            "matter_id": args[0], "unit_id": "unit-1", "occurrence_id": args[1],
            "version_id": args[2], "provider_version_id": "v-1", "source_ref": "b2://vault/source",
            "source_kind": "human_messaging", "attribution": "second_party",
        }

    async def get_generation(self, *args):
        self.calls.append(("generation", args))
        return None if not self.generation_exists else {
            "generation_id": args[-1], "parser_id": "native-sms", "parser_version": "1.0.0",
        }

    async def list_records(self, *args, after_ordinal=-1, limit=100):
        self.calls.append(("records", args, after_ordinal, limit))
        rows = [r for r in self.records if r["ordinal"] > after_ordinal]
        return {
            "items": rows[:limit],
            "next_after_ordinal": rows[limit-1]["ordinal"] if len(rows) > limit else None,
        }


def row(i, text, kind="message"):
    return {
        "ordinal": i, "native_id": f"/messages/{i}",
        "kind": kind, "content": text, "role": "user", "occurred_at": None,
        "known_at": None, "raw_time": None,
        "locator": {"format": "smsbackuprestore-xml", "child_index": i},
        "parent_native_ids": [], "branch_id": None, "native": {},
    }


def inspect(store, **kw):
    return asyncio.run(taro.inspect_generation(
        store, "matter", "occ", "version", "generation", **kw
    ))


def test_preserves_exact_source_generation_and_locator():
    data = inspect(DummyStore([row(0, "Original")]))
    assert data["status"] == "ok"
    assert data["pin"]["source"]["occurrence_id"] == "occ"
    assert data["pin"]["generation"]["generation_id"] == "generation"
    assert data["items"][0]["locator"]["child_index"] == 0
    assert data["items"][0]["source_pin"]["source_ref"] == "b2://vault/source"
    assert data["graph_status"].startswith("No graph edges inferred")


def test_missing_source_and_generation_are_not_fake_empty_success():
    assert inspect(DummyStore(source=False))["status"] == "source_missing"
    assert inspect(DummyStore(generation=False))["status"] == "generation_missing"


def test_literal_find_retains_real_records_and_no_fabricated_candidates():
    data = inspect(DummyStore([row(0, "One"), row(1, "Send the actual file")]),query="ACTUAL")
    assert data["operation"] == "literal_find"
    assert [x["ordinal"] for x in data["items"]] == [1]
    assert taro.explicit_assertions([row(1, "He lied to me")]) == []


def test_exact_next_cursor_cannot_skip_matches_from_scanned_page():
    store = DummyStore([row(i,"match") for i in range(8)])
    p1 = inspect(store,limit=3,scan_limit=6)
    assert [v["ordinal"] for v in p1["items"]] == [0, 1, 2]
    assert p1["next_after_ordinal"] == 2
    p2 = inspect(store,limit=3,scan_limit=6,after_ordinal=p1["next_after_ordinal"])
    assert [v["ordinal"] for v in p2["items"]] == [3, 4, 5]


def test_scan_limit_reports_incomplete_scan_not_absent_corpus():
    data = inspect(DummyStore([row(i,"unmatched") for i in range(10)]),
                   query="absent",scan_limit=3)
    assert data["searched_count"] == 3
    assert data["items"] == []
    assert data["complete_generation"] is False
    assert data["next_after_ordinal"] == 2


def test_long_original_content_bounded_but_locator_retained():
    data = inspect(DummyStore([row(0,"x"*4000)]))
    assert len(data["items"][0]["content"]) == taro.EXCERPT_CHARS
    assert data["items"][0]["content_truncated"] is True


@pytest.mark.parametrize("options",[
    {"after_ordinal":-2},{"limit":0},{"scan_limit":501},
    {"query":""},{"query":"x"*501},{"limit":True}
])
def test_invalid_search_bounds_fail_closed(options):
    with pytest.raises(taro.InvestigationInvalid):
        inspect(DummyStore(),**options)


def test_only_existing_source_linked_assertions_are_candidates():
    alleged = row(2,"An assertion",kind="ctx_statement")
    alleged["native"]={"assertion":{"source_spans":[{"start":2,"end":4}],"predicate":"reported"}}
    assertions=taro.explicit_assertions([alleged,row(3,"Phrasing that looks accusatory")])
    assert len(assertions)==1
    assert assertions[0]["status"]=="unreviewed_candidate"


def test_brain_does_not_infer_factual_contradiction_from_text():
    rows=[{"entityId":"p","predicate":"says","status":"unreviewed","qualifiers":{}},
          {"entityId":"p","predicate":"says","status":"unreviewed","qualifiers":{}}]
    assert brain.competing_assertions(rows)==[]
    rows[1]["status"]="competing"
    assert brain.competing_assertions(rows)[0]["resolved"] is False


def test_brain_as_lived_fence_uses_recorded_at_and_known_at():
    fact={"recordedAt":"2024-01-02T00:00:00+00:00"}
    assert not brain.visible_at(fact,known_at=datetime(2024,1,1,tzinfo=timezone.utc))
    assert brain.visible_at(fact,known_at=datetime(2024,1,3,tzinfo=timezone.utc))


class DummyGraph:
    mapping=SimpleNamespace(lane="evidence")
    def page(self,pin,id,after="",limit=25,family=None):
        assert pin=="AUTHORIZED"
        assert id=="hash123"
        return {
            "items":[{"id":"c1","family":"relationships","status":"ready",
                      "locator":"/relationships/0","candidate":{"record_type":"ctx_relationship_assertion"}}],
            "total":1,"loaded":1,"remaining":0,"next":None,
            "metadata":{"extractor":"semantica"},"pin":{"generation":"g1"}
        }
    def inspect(self,pin,id,candidate_id):
        assert pin=="AUTHORIZED" and id=="hash123" and candidate_id=="c1"
        return {"candidate":{"id":"c1"},"endpoints":[{"role":"subject","payload":{"source_spans":[2]}}],
                "projection_id":"hash123","lane":"evidence","selection_state":"not_selected"}


def test_graph_uses_existing_exact_pin_adapter_no_new_edges():
    g=DummyGraph()
    page=graph.browse_retained_graph(g,"AUTHORIZED","hash123")
    assert page["store"]=="neo4j/dozerdb"
    assert page["items"][0]["candidate_id"]=="c1"
    assert "person" not in page
    detail=graph.inspect_retained_assertion(g,"AUTHORIZED","hash123","c1")
    assert detail["endpoints"][0]["role"]=="subject"


@pytest.mark.parametrize("bad",[
    {"projection_id":""},
    {"projection_id":"hash123","limit":100},
    {"projection_id":"hash123","family":"gaslights"},
])
def test_graph_refuses_unmapped_unbounded_requests(bad):
    with pytest.raises(graph.GraphSelectionError):
        graph.browse_retained_graph(DummyGraph(),"AUTHORIZED",**bad)
