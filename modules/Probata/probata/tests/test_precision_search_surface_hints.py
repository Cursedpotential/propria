"""Saved ontology hints must reach lexical retrieval independently."""
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from server.api import precision_search, unified_search


class TestSurfaceHints(IsolatedAsyncioTestCase):
    async def _assert_retrieval(self, surfaces: str) -> None:
        terms = []

        async def fake_sql(query, **bindings):
            terms.append(bindings["term"])
            return [[]]

        async def fake_search(*args, **kwargs):
            return {"scope_status": {"messages": {"available": True}}, "items": []}

        body = precision_search.PrecisionSearchRequest(
            query="sample request", fuzzy_edit_distance=0, context_turns=0
        )
        request = SimpleNamespace(state=SimpleNamespace(subject_uid="test-user"))
        rule = {"surface_hints": surfaces, "fuzzy_match": False}

        with patch.object(precision_search, "_sql", side_effect=fake_sql), patch.object(
            unified_search, "search", side_effect=fake_search
        ):
            selected, receipt = await precision_search._stage1_candidates(
                request, body, rule, [], []
            )

        expected = ["sample request", "first phrase", "second phrase"]
        self.assertEqual(selected, [])
        self.assertEqual(terms, expected)
        self.assertEqual(receipt["terms_checked"], expected)
        self.assertEqual(receipt["terms_skipped"], 0)

    async def test_semicolon_delimited_surfaces(self):
        await self._assert_retrieval("first phrase; second phrase")

    async def test_legacy_comma_delimited_surfaces(self):
        await self._assert_retrieval("first phrase, second phrase")

    async def test_mixed_separators_deduplicate_and_skip_empty(self):
        await self._assert_retrieval(" first phrase ; , second phrase, first phrase ; ")
