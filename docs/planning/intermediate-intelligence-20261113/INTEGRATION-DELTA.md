# Existing-repository audit and implementation delta

App Planning & Handoff stage 5 uses its existing-codebase branch. No greenfield scaffold is generated, no existing AGENTS.md is overwritten, and no stub service or helper database is created.

Retain current instruction ownership: root AGENTS.md/OWNER-RULES, Probata/server contracts and analysis/API/Temporal instructions, current Studio membership ownership, Brain fork provenance/contribution rules and active Workbench consumer rules. The input package is design/reference data, not a new agent instruction hierarchy.

| Delta | Existing home | Reason |
|---|---|---|
| Intermediate Pydantic contracts and payloads | `server/contracts/` | Import-light owning schema; generated JSON Schema |
| Pure source/ELT/LangExtract adapters and bounded validation | `server/analysis/intermediate/` | Compose existing source/atom/work primitives without replacing parsers |
| Native immutable revision/read/view service | Same domain boundary through current platform connection | Full typed payloads exceed Brain's native candidate wire format |
| Thin API registration | `server/api/` and existing create_app | One backend and generated OpenAPI |
| Versioned vocabulary/example changes | Existing Brain custom pack and adapter locations | Shared extraction contract, preserving upstream/core boundaries |
| Meaningful validation/connected fixtures | Existing Probata tests/scripts | Verify source coordinates, attribution, reference closure, history and adapter boundaries |
| Consumer changes, where required | Existing Workbench module | Shared record views and exact source opening |

This is the proposed delta, not a claim every row is implemented. Exact touched files and test/deploy states belong in IMPLEMENTATION.md as work lands. Do not encode new global behavioral rules in an AGENTS addendum: current owner instructions already control this integration.
