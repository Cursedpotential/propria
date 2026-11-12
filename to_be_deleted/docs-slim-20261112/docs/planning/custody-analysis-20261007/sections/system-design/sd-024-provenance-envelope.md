## Provenance envelope

Every material statement, event account, observation, hypothesis, finding, and reviewed proposition must resolve to:

```json
{
  "source_ref": "ctx_source:…",
  "source_version_ref": "ctx_source_version:…",
  "locator_ref": "ctx_locator:…",
  "content_unit_ref": "ctx_content_unit:…",
  "supporting_excerpt": "bounded excerpt",
  "transformation_path": ["ctx_transformation:…"],
  "extractor": {
    "name": "…",
    "version": "…",
    "model": "…",
    "prompt_version": "…",
    "configuration_version": "…"
  },
  "uncertainty": {
    "extraction": {"state": "…", "reasons": []},
    "identity": {"state": "…", "reasons": []},
    "temporal": {"state": "…", "reasons": []},
    "interpretation": {"state": "…", "reasons": []},
    "source_completeness": {"state": "…", "reasons": []},
    "legal_relevance": {"state": "…", "reasons": []}
  },
  "review_state": "unreviewed|needs_review|reviewed|rejected|superseded"
}
```

No universal truth score should be calculated.

