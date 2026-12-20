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


class OrthogonalStateTests(unittest.TestCase):
    def test_react_composes_with_every_structure(self):
        for structure in ("graph-of-thoughts", "tree", "sequential", "forest", "network"):
            state = process.start("graph-of-thoughts", "root", {
                "method": "graph-thinking", "structure": structure, "react_enabled": True,
            })
            self.assertEqual(state["structure"], structure)
            self.assertTrue(state["react_enabled"])
            self.assertNotEqual(state["stage"], "complete")
            # ReAct is an orthogonal layer: it is on by default regardless of structure.
            self.assertTrue(state.get("react_enabled"))

    def test_react_defaults_on(self):
        state = process.start("graph-of-thoughts", "root", {"method": "graph-thinking"})
        self.assertTrue(state.get("react_enabled", False))

    def test_sequential_dual_role_shares_one_run_state(self):
        state = process.start("sequential-thinking", "root", {
            "method": "thinking-second-order", "structure": "sequential",
            "sequential_orchestration": True,
        })
        self.assertTrue(state["sequential_orchestration"])
        self.assertIn("tips", state)
        self.assertEqual(state["tips"], {"main": "root"})
        # A second step continues the same branch rather than spawning a run.
        root = type("R", (), {"id": "root"})()
        state2, _, _ = process.advance(state, {"kind": "thought", "title": "next"}, "step-2",
                                       [{"id": root, "kind": "start", "branch": "main"}])
        self.assertEqual(state2["tips"]["main"], "step-2")

    def test_failed_step_records_revision_keeps_task_open(self):
        # ReAct loop: thought -> action -> failed observation -> revision, task stays open.
        state = process.start("react", "root", {"method": "graph-thinking", "react_enabled": True})
        root = type("R", (), {"id": "root"})()
        state, _, _ = process.advance(state, {"kind": "thought", "title": "Consider"}, "thought-a",
                                      [{"id": root, "kind": "start"}])
        state, _, _ = process.advance(state, {"kind": "action", "title": "Check"}, "action-a",
                                      [{"id": type("R", (), {"id": "thought-a"})(), "kind": "thought"}])
        state, _, _ = process.advance(state, {"kind": "observation", "title": "Result", "text": "failed",
                                            "attempt": {"outcome": "failed"}}, "obs-a",
                                      [{"id": type("R", (), {"id": "action-a"})(), "kind": "action"}])
        self.assertNotEqual(state["stage"], "complete")
        state, _, _ = process.advance(state, {"kind": "revision", "title": "Retry"}, "rev-a",
                                      [{"id": type("R", (), {"id": "obs-a"})(), "kind": "observation"}])
        self.assertEqual(state["iteration"], 2)
        self.assertNotEqual(state["stage"], "complete")

    def test_network_allows_cycles_no_cycle_ban(self):
        for structure in ("network", "dag", "forest"):
            state = process.start("graph-of-thoughts", "root", {"method": "thinking-first-principles",
                                                                "structure": structure})
            # Network (and graph-family) topologies impose no cycle ban: all step
            # kinds remain available, including merge for many-to-many links.
            self.assertIn("branch", process.allowed(state))
            self.assertIn("merge", process.allowed(state))

    def test_objective_anchoring_and_subtasks(self):
        subtasks = [{"id": "s1", "title": "Review option A", "status": "open", "dependencies": [],
                     "revision": 0, "verification": "cited evidence"},
                    {"id": "s2", "title": "Review option B", "status": "open", "dependencies": ["s1"],
                     "revision": 0, "verification": ""}]
        state = process.start("graph-of-thoughts", "root", {
            "method": "thinking-first-principles", "structure": "network",
            "objective": "Pick the cheaper schedule.",
            "deliverable": "Pricing decision memo.",
            "constraints": ["cite a source"],
            "success_criteria": ["both options reviewed"],
            "subtasks": subtasks,
        })
        self.assertEqual(state["objective"], "Pick the cheaper schedule.")
        self.assertEqual(state["deliverable"], "Pricing decision memo.")
        self.assertEqual(state["constraints"], ["cite a source"])
        self.assertEqual(state["success_criteria"], ["both options reviewed"])
        self.assertEqual(len(state["subtasks"]), 2)
        self.assertEqual(state["subtasks"][0]["verification"], "cited evidence")
        # Graph completion does not complete the task; subtasks persist untouched.
        state2, _, _ = process.advance(state, {"kind": "thought", "title": "Done"}, "thought-x",
                                       [{"id": type("R", (), {"id": "root"})(), "kind": "start"}])
        self.assertNotEqual(state2["stage"], "complete")
        self.assertEqual(state2["subtasks"], state["subtasks"])
        # Subtasks can be revised independently of the graph.
        state3, _, _ = process.advance(state2, {"kind": "thought", "title": "revise",
                                                "subtasks": [{"id": "s1", "status": "done"}]}, "thought-y",
                                     [{"id": type("R", (), {"id": "thought-x"})(), "kind": "thought"}])
        self.assertEqual(state3["subtasks"][0]["status"], "done")


class TaxonomyTests(unittest.TestCase):
    def test_new_structure_and_categories_persist(self):
        state = process.start("graph-of-thoughts", "root", {"method": "graph-thinking",
            "structure": "cognitive_orchestration", "thinking_modes": ["systems", "second_order", "bogus"],
            "techniques": ["pre_mortem", "not-a-technique"], "depth": "adaptive", "manual_lock": True})
        self.assertEqual(state["structure"], "cognitive_orchestration")
        self.assertEqual(state["thinking_modes"], ["systems", "second_order"])
        self.assertEqual(state["techniques"], ["pre_mortem"])
        self.assertEqual(state["depth"], "adaptive")
        self.assertTrue(state["manual_lock"])
        self.assertIn("merge", process.allowed(state))

    def test_legacy_react_maps_to_react_enabled(self):
        state = process.start("graph-of-thoughts", "root", {"method": "graph-thinking", "structure": "react"})
        self.assertEqual(state["structure"], "react")
        self.assertTrue(state["react_enabled"])
        self.assertIn("action", process.allowed(state))

    def test_defaults_stay_silent_and_orthogonal(self):
        state = process.start("graph-of-thoughts", "root", {"method": "graph-thinking"})
        self.assertEqual(state["thinking_modes"], [])
        self.assertEqual(state["techniques"], [])
        self.assertEqual(state["depth"], "micro")
        self.assertFalse(state["manual_lock"])
        self.assertTrue(state["react_enabled"])
        self.assertTrue(state["sequential_orchestration"])


class ProcessStepTests(unittest.TestCase):
    def setUp(self):
        self.root = process.start("graph-of-thoughts", "root", {"method": "graph-thinking"})

    def test_parents_for_sequential_uses_tips(self):
        state = process.start("sequential-thinking", "root", {"method": "thinking-second-order",
                                                              "structure": "sequential"})
        parents = process.parents_for(state, {"kind": "thought"})
        self.assertEqual(parents, ["root"])


if __name__ == "__main__":
    unittest.main()
