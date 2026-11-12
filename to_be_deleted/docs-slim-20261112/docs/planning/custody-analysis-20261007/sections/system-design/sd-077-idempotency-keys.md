### Idempotency keys

- Source: origin system plus stable upstream ID.
- Source version: source plus upstream revision or immutable version fingerprint.
- Content unit: source version plus locator plus unit type.
- Transformation: input generation plus transformer/configuration version.
- Statement: content unit plus extractor/prompt version plus ordinal.
- Event account: statement set plus extractor version plus ordinal.
- Relationship assertion: subject, predicate, object, supporting account, valid interval.
- Finding: investigation run, normalized proposition, revision.
- Handoff: finding revision, selected context set, human decision revision.

