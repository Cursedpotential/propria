import asyncio
import unittest

from code_mode import execute, discover, ProgramError


class FakeWorkspace:
    def __init__(self):
        self.writes = []

    def dispatch(self, name, args):
        if name == "list":
            return [{"id": "fixture-1", "path": "fixture.txt"}]
        if name == "note":
            self.writes.append(args)
            return {"revision": len(self.writes)}
        raise ValueError(name)


class CodeModeTests(unittest.TestCase):
    def test_search(self):
        self.assertEqual(discover("note")["operations"][0]["name"], "note")

    def test_composed_read_and_write(self):
        workspace = FakeWorkspace()
        self.assertEqual(asyncio.run(execute(workspace,
            "items = discovery.list()\nitems[0]['id']")), "fixture-1")
        self.assertEqual(asyncio.run(execute(workspace,
            "items = discovery.list()\ndiscovery.note(id=items[0]['id'], ordinal=1, body='test')")),
            {"revision": 1})
        self.assertEqual(workspace.writes[0]["body"], "test")

    def test_workflow_lookup(self):
        self.assertTrue(asyncio.run(execute(FakeWorkspace(),
            "library.read('workspace-boundary')")).startswith("# Workspace boundary"))

    def test_unsupported_calls(self):
        for code in ["import os\nos.getcwd()", "discovery._private()",
                     "discovery.unknown()", "library.read('../secrets')"]:
            with self.subTest(code=code), self.assertRaises(ProgramError):
                asyncio.run(execute(FakeWorkspace(), code))


if __name__ == "__main__":
    unittest.main()
