# Independent review: passage embedding request correction

**Finding: no blocking defect in this one-line correction.** It is appropriate for the diagnosed ordinary-run failure. This review does not claim that the subsequent normal index run has succeeded.

## Exact reviewed change

Baseline release: `41c03382be13d5387c8c9109a3fbb5fefe4ffc5b`.

File: `modules/Probata/probata/scripts/docstore/flow_docs.py`.

| Version | SHA-256 |
|---|---|
| Released baseline | `e0d8a7d671daf9f61d0c9c3e819fac51b49721a5e1cdabe2da15783fb362a5ad` |
| Reviewed candidate | `0c7de7e664f6d6831548b86d80968c800b2b718b039bd5f5effd34d188ef9ff8` |

The independently inspected diff has exactly one added line and no removed lines:

```python
extra_body={"input_type": EMBEDDING_SETTINGS.input_type("passage")},
```

It is added to the existing `LiteLLMEmbedder` constructor in `configure_environment()`.

## Why this resolves the observed request defect

The retained failure investigation identifies the initial installed CocoIndex embedder's dimension probe as the request rejected for missing asymmetric `input_type`. Constructor placement is the correct scope: it supplies the purpose to that initial probe and to the ordinary/contextual chunk requests that use the same configured `EMBEDDER` context. Adding the value only at an individual chunk call would leave the initialization failure unresolved.

The candidate reads the passage purpose from the existing shared embedding registry. That registry already declares separate `query` and `passage` values. The inspected recall implementation continues to use the registry's query purpose. The correction therefore keeps the two sides of the asymmetric embedding contract consistent.

The diff preserves the existing model, endpoint, credential lookup, environment identity, registry, vector-dimension contract and tracking ownership. It adds no alternate provider, new service, schema change, source selection, lifecycle mutation or manual tracking reset.

The installed embedder's kwargs participate in its memo identity, as recorded in the source-level failure investigation. The normal engine may recompute affected embeddings after this correction; that dependency must remain visible rather than being bypassed.

## Evidence assessed

- Independently compared the candidate against the released source and confirmed the one-line diff and candidate SHA-256.
- Read the shared registry and both actual passage-embedding consumers in `flow_docs.py`, plus the existing query-embedding request in `recall.py`.
- Read `failure-6d3bc7ab.md`, including the retained failing run/log identity and installed-SDK forwarding analysis.
- Read the implementation agent's `embedding-passage-probe.json`. It records two tiny synthetic requests through the installed embedder, with a 2,048-dimension initial probe and a 2,048-value finite passage vector, no source documents sent, no credentials/vectors logged, no database/index mutation and no hotpatch.
- The same probe receipt records successful syntax compilation in the existing VPS devbox with an exact candidate hash match.

No additional provider request or test was run by this independent reviewer; the recorded focused probe resolves the concrete constructor-forwarding risk.

## Release boundary

Root owns normal commit, deployment and retry. The failed run/publication remains failed in its durable history. The ordinary retry must produce its own finished worker receipt and fresh attribution before the source-publication or lifecycle cleanup is called complete. Post-run retrieval verification will use the final 39-source cleanup scope: 37 transitions and two already superseded sources.

