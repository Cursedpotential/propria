# Server-only Workbench message SDK
The browser uses the existing authenticated message API. Its message read
operations execute using the official JavaScript SDK, with the standard
normalized timeline page selected by Surqlize. Advanced text/graph predicates
use existing native SurrealQL projections through the same SDK. Python retains
the canonical source-link/attachment mapping and revisioned write contracts.

The compiled API includes Node, pinned npm dependencies and the compiled
adapter. Credentials are supplied by the existing server-side AnalysisDBConfig
through a subprocess pipe; no browser credentials, additional service, database
access method or deployment address is introduced. The public API exposes only
existing message operations and never accepts arbitrary SQL.

Fixture validation: create an isolated disposable SurrealDB 4.x memory server,
supply FIXTURE_URL, FIXTURE_NAMESPACE=fixture, FIXTURE_DATABASE=fixture,
FIXTURE_USER and FIXTURE_PASSWORD to node fixture.test.mjs after building.
Never point the fixture at a production database.

Surqlize 0.1.0 is the currently published npm release. Its generated TypeScript
declaration contains a reserved-keyword alias typo; the exact declaration-only
repair is applied before compiling. The JavaScript runtime is unchanged.
