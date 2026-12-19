"""Run inside the Think worker environment with python -m unittest."""
import tempfile
import unittest
from pathlib import Path

import process
from store import ThinkRouter


class DecisionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.skv"
        self.router = ThinkRouter(self.path, None)
        initial = self.router.dispatch("think_step", dict(kind="start", title="Release strategy",
            text="Compare rollback and cost", method="graph-thinking", mode="graph-of-thoughts"))
        self.graph = initial["graph"]
        self.run = initial["run"]

    def step(self, kind, *parents, title=None, **fields):
        return str(self.router.dispatch("think_step", dict(graph=self.graph,
            kind=kind, title=title or kind, text="Test fixture", parents=list(parents), **fields))["entry"]["id"].id)

    def resume(self):
        return self.router.dispatch("think_resume", dict(graph=self.graph, run=self.run))

    def review(self, option):
        check = self.step("action", option)
        with self.assertRaises(ValueError):
            self.step("observation", check)
        outcome = self.step("observation", check, source="hypothetical / test rollback")
        return self.step("critique", outcome)

    def test_reject_map_and_reopen_saved_comparison(self):
        with self.assertRaises(ValueError):
            self.step("conclusion")
        first = self.step("branch", title="Incremental")
        with self.assertRaises(ValueError):
            self.step("branch", title="incremental")
        second = self.step("branch", title="Single cutover")
        with self.assertRaises(ValueError):
            self.step("merge", first, second)
        with self.assertRaises(ValueError):
            self.step("observation", first, source="fixture")
        a = self.review(first)
        with self.assertRaises(ValueError):
            self.step("conclusion", a)
        self.router.dispatch("think_checkpoint", dict(graph=self.graph, run=self.run, summary="One reviewed"))
        self.router = ThinkRouter(self.path, None)
        self.assertEqual(self.resume()["checkpoint"]["text"], "One reviewed")
        b = self.review(second)
        with self.assertRaises(ValueError):
            self.step("merge", first, b)
        previous = self.step("merge", a, b)
        updated = self.step("revision", a)
        with self.assertRaises(ValueError):
            self.step("conclusion", previous)
        self.review(updated)
        comparison = self.step("merge")
        with self.assertRaises(ValueError):
            self.step("conclusion", previous)
        result = self.step("conclusion", comparison)
        self.router = ThinkRouter(self.path, None)
        resumed = self.resume()
        self.assertEqual(str(resumed["conclusion"]["id"].id), result)
        self.assertFalse(resumed["conclusion"]["grounded"])
        current = resumed["process"]
        self.assertEqual(current["allowed"], [])
        exported = process.remap(current, lambda key: "hosted-" + key)["decision"]
        self.assertEqual(exported["result"], "hosted-" + result)
        self.assertEqual(exported["options"][1]["tip"], "hosted-" + b)
        self.assertEqual(current["decision"]["result"], result)
        data = self.router.dispatch("graph_read", dict(graph=self.graph))
        self.assertTrue(any(e.get("preview") for e in data["entries"]))
        linked = self.router.dispatch("think_step", dict(kind="start", graph=self.graph,
            title="Follow up", text="Change one premise", method="graph-thinking"))
        self.assertNotEqual(linked["graph"], self.graph)
        self.assertEqual(linked["source_graph"], self.graph)
        self.assertEqual(self.resume()["process"]["stage"], "complete")

    def test_supporting_method_and_reversal(self):
        a = self.step("branch", title="Route A")
        b = self.step("branch", title="Route B")
        first = self.review(a)
        second = self.review(b)
        merged = self.step("merge", first, second)
        revised = self.step("revision", first, method="thinking-thought-experiment", depth="micro")
        self.assertEqual(self.resume()["process"]["decision"]["options"][0]["next"], "action")
        with self.assertRaises(ValueError):
            self.step("conclusion", merged)
        checked = self.review(revised)
        state = self.resume()
        self.assertEqual(state["process"]["decision"]["options"][1]["tip"], second)
        self.assertEqual(next(x for x in state["frontier"] if str(x["id"].id) == checked)["method"], "graph-thinking")
        self.step("merge")
        self.step("conclusion", title="Use route B")
        self.assertEqual(self.resume()["conclusion"]["title"], "Use route B")

    def test_three_options(self):
        options = [self.step("branch", title=name) for name in ("A", "B", "C")]
        a, b, c = [self.review(option) for option in options]
        with self.assertRaises(ValueError):
            self.step("merge", a, b)
        self.step("merge", a, b, c)
        self.step("conclusion")

    def test_legacy_and_other_modes(self):
        for mode in ("react", "sequential-thinking", "tree-of-thoughts"):
            self.assertNotIn("decision", process.start(mode, "root", {"method": "graph-thinking"}))
        legacy = process.start("graph-of-thoughts", "root", {"method": "plan"})
        self.assertIn("conclusion", process.allowed(legacy))
        self.assertNotIn("decision", legacy)
