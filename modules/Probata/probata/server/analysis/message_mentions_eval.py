"""Score source-local mention candidates against immutable reviewed fixtures.

Run separately from ingestion, with no provider API, graph or evidence mutations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def score(fixtures: list[dict], results: list[dict]) -> dict:
    """Count strict label-and-offset matches; retain per-label FP/FN totals."""
    by_id = {result["message_id"]: result for result in results}
    fixture_ids = [fixture["input"]["id"] for fixture in fixtures]
    if (len(by_id) != len(results) or len(set(fixture_ids)) != len(fixtures)
        or set(by_id) != set(fixture_ids)):
        raise ValueError("Result IDs must match every fixture exactly once")

    def key(m):
        return (m["role"], m["cp_start"], m["cp_end"], m["exact_text"])

    labels: dict[str, Counter] = {}
    for fixture in fixtures:
        row = fixture["input"]
        result = by_id[row["id"]]
        digest = hashlib.sha256(row["body"].encode("utf-8")).hexdigest()
        if (result["body_sha256"] != digest
            or result["source"] != row["source"]):
            raise ValueError("Result source or body revision differs from fixture")
        expected = Counter(map(key, fixture["expected"]))
        actual = Counter(map(key, result["mentions"]))
        for field, counts in (("tp", expected & actual), ("fp", actual - expected),
                               ("fn", expected - actual)):
            for candidate, n in counts.items():
                labels.setdefault(candidate[0], Counter())[field] += n

    def metrics(counts):
        tp, fp, fn = (counts.get(field, 0) for field in ("tp", "fp", "fn"))
        return {"tp": tp, "fp": fp, "fn": fn,
                "precision": tp / (tp + fp) if tp + fp else None,
                "recall": tp / (tp + fn) if tp + fn else None,
                "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None}

    return {"messages": len(fixtures), "micro": metrics(sum(labels.values(), Counter())),
            "per_label": {label: metrics(counts) for label, counts in sorted(labels.items())}}


def main():
    """Read the fixture and an exact runner result JSON array; print aggregate metrics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    args = parser.parse_args()
    fixtures = json.loads(args.fixture.read_text(encoding="utf-8"))
    results = json.loads(args.results.read_text(encoding="utf-8"))
    print(json.dumps(score(fixtures, results), indent=2))


if __name__ == "__main__":
    main()
