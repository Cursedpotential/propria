**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Workbench — current module guidance

Start with [Probata's module guide](../../AGENTS.md) and the [browser application guide](web/AGENTS.md#active-workbench-design-authority). [PRP-002 §§4–5](../../../../../docs/specifications/PRP-002_System_Architecture.md#4-end-to-end-intended-workflow) and the owning contracts govern search, source inspection, adoption, separate processing and source-specific review. Preserve exact source identity and provenance, whole-package boundaries, authorization and actual workflow receipts.

The November 28 owner review rejected the existing Search, Container Studio and Intake interfaces. The [UI audit and concepts](../../../../../docs/design/ui-ux-audit-20261128/README.md) document exploratory proposals. The [current design scope](../../../../../docs/design/workspace-system/APPROVAL.md#current-scope-after-the-november-28-ui-review) identifies retained visual primitives and the frontend-only TASK-72 authorization. Historical Sources/Review step layouts and the old unified-operator mockup are not current implementation authority.

The legacy Operator Console and its LanceDB staging design remain retired. Preserve working source readers, specialized interaction and the existing shared chat controller while current workflow design proceeds. Browser state cannot establish adoption, review, source identity or completion by itself.

Run project execution and browser verification on the existing VPS. Coordinate the existing source, UI, donor and runtime lanes; use exact paths and preserve other agents' work. Read narrower guides only when entering their scope.
