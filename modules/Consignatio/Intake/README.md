# Intake — source processing and retained interfaces

Intake contributes source processing, version-pinned readers, native source/attachment adapters and workspace access between Studio adoption and Probata. RAGFlow supplies relevant processing and retrieval functionality; Retab/Extend document capabilities serve both Analysis and Legal. The existing Platform API and Go/Temporal workflow own execution.

Start with the [Intake agent guide](AGENTS.md) and [retained Platform interfaces](docs/contracts/platform-interfaces.md). Use [Consignatio source management](../docs/specifications/source-management.md) for Holdings, Studio, storage and downstream ownership, and the [Studio contract](../ContainerStudio/docs/contracts/adoption-and-placement.md) for adoption, membership and approved placement.

## Work in the existing implementation

The retained backend is `backend/src/casebible_index/`. Trace mounted operations and current callers before changing source. An older standalone frontend, adapter or command remaining in the tree is not evidence of deployment or a second application authority.

Follow the [development guide](docs/DEVELOPMENT.md) and [shared engineering standards](../../../docs/specifications/standards/engineering.md). Execute on the existing VPS devbox. Verify current module commands; the older npm backend scripts use a Windows virtual environment and cannot be presented as verified Linux commands.

## Current work

[Ownership reconciliation](../docs/planning/ownership-reconciliation.md) connects the current contracts to their existing implementation tasks. UI proposals, donor source reconciliation and runtime integration remain with their assigned owners. Source review, prototypes, static checks and deployed acceptance have different evidence requirements.

Historical product plans, receipts and schema proposals are targeted audit sources. They do not override the current module contracts or authorize a runtime change.
