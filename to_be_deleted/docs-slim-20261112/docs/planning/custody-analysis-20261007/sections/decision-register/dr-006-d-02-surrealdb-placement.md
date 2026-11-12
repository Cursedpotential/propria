### D-02 — SurrealDB placement

**Status: RESOLVED, exact identifiers VERIFY**

Use a **dedicated SurrealDB analytical database**, not the provisional shared `fct/case` target.

Recommended logical placement:

```text
namespace: fct
database: analysis
```

If those names collide with deployed objects, the inspection agent may recommend equivalent names but may not silently place the schema in a shared operational or evidence database.

Reasons:

- Database-level editor permissions must not expose formal evidence or operational records.
- Analytical retention and reprocessing differ from custody and promotion rules.
- The graph-of-graphs requires many schema-full analytical tables.
- A dedicated database makes credential isolation and backup testing clearer.

**BLOCKER:** Verify the deployed SurrealDB version, namespace inventory, database inventory, permission behavior, backup procedure, vector support, full-text support, geospatial support, transaction behavior, and migration mechanism before choosing exact DDL.

