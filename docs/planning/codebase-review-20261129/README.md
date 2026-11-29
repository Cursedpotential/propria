# Codebase review 2026-11-29: modularity audit, reviewed and extended

- **Reviewed:** the 22-row modularity audit (baseline `c7c1ba5be`) and its 11-28 implementation, checked against first-party `modules/` code at `main` `3fdbee305`. 22-row tally: 4 done, 7 partly done, 11 open, 0 regressed.
- `01-structure-and-debt.md`: module map, the 22-row status with file:line evidence, new debt, literal counts, and the Stele cross-reference.
- `02-module-boundaries.md`: 13 shallow, duplicated or crossed seams and the existing owner that replaces each, with Stele and Engram cross-references.
- `03-simplification-report.html`: 12 ranked simplifications, the open owner decisions, and what was not covered.
- Top five actions:
  1. Holdings: one file server; separate read and read-write tool servers (re-scope TASK-68/69).
  2. Delete the Python Temporal worker (TASK-27).
  3. One queue; remove the `superindex` and `evidence-pipeline` queues (TASK-27).
  4. Remove the live Neo4j code (no task exists).
  5. Declare each host, bucket and model once; delete the dead-model defaults (TASK-27/37).
