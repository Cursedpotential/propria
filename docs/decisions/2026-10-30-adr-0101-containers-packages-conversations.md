# ADR-0101: containers, packages, conversation layers, party and device labels

**Status:** accepted (owner, 2026-10-30). Repo copy of Docstore `adr:propria_0101` (Engram `conv_LIAW0tr3UuqP0gOifEKEg`), placed in the repo 2026-10-31 so agents stop losing it. These are requirements; the record does not claim they are implemented. Where older wording conflicts with this record, this record governs.

## 1. Vocabulary

- **Container**: one export as it arrived (a whole Facebook download, a Claude export zip, one SMS backup). It is kept intact and never split.
- **Package**: a group of files inside one container that together hold one related or interconnected set of data. It is the processing unit, not a conversation. Examples: Messenger `message_1..7.json` plus the images, videos and emoji folders they reference; SMS XML plus its extracted attachments folder; AI chat JSON files plus their assets. In code, `unit` means package.
- **Human conversation layer**: actual human communications and their normalized messages, drawn from many sources and platforms.
- **AI conversation layer**: AI chats, kept separate from messaging. AI chats are packages but not messaging.
- "Dataset" is not a separate object.

## 2. Rules

- A container holds one or many packages.
- A package never spans containers.
- Each medium, device and export form is its own package, including two forms on the same platform.
- Packages may overlap without copying.
- Processing runs per package.

## 3. Selecting and marking

- The catalog (Superindex) provides search and the tree.
- Selection is checked against B2, and each member's B2 version is recorded.
- The catalog may lag, so the change-detection updater is part of the work, or the tree refreshes the folder.
- **Marking** is a catalog mark plus a mechanical manifest file. It moves, copies and deletes nothing, and the files may already be in their home.
- Propria refuses to split, move or delete marked members.
- A refresh never drops a mark. A changed or missing member is flagged.

## 4. Manifests

Manifests sit **next to** the files.

- **Container manifest** records:
  - the archive's B2 version, size and every entry (path, size, CRC);
  - the extracted files (path, size, B2 version), mapped to their entries;
  - mismatches, listed explicitly;
  - who marked it, when, and a revision number.
- **Package manifest** references container members.
- Revisions are kept as B2 versions.
- Proposed naming: `<name>.zip`, `<name>/`, `<name>.propria.json`, `<name>.packages/<pkg>.propria.json`.

## 5. Archives

- The original zip stays next to its extracted copy, and work runs on the extracted files.
- The archive becomes immutable. Use B2 Object Lock legal hold or retention if available; otherwise copy it to a locked bucket and record that in the manifest. Either way, Propria refuses to delete or overwrite it.
- The extract step (zip and tar.gz, streaming, no cap) runs if only the archive exists; otherwise it verifies the extracted copy.
- Case Vault placement is a separate, later, container-level step. If the container is already in its home, placement is verify-plus-receipt only.

## 6. Conversations

Human conversations:
- A human conversation is an actual exchange.
- The same people have many distinct conversations, and a conversation may span platforms (most do).
- A single source's thread is a record of messages from that source, not the conversation itself.
- Every message traces to its package, member and native record.
- The same message found in two sources becomes two linked occurrences, never merged away, and counts as one origin.
- Conversation boundary rules are a later design.

AI conversations:
- Each AI conversation is normalized once per conversation, with no per-turn relational rows.
- Its turns are searchable (see the root `AGENTS.md` search rule, 2026-10-31).
- AI conversations are always context, never evidence (provisional, pending Brain/Synapse).

## 7. Parties (relative to the owner)

- **First party**: the owner (own devices, accounts, communications).
- **Second party**: the other direct participant (Katrina, in conversations with the owner).
- **Third party**: anyone outside that relationship (others, platforms, carriers, courts, schools).

There are two labeled axes:
- **Source party**, per package: whose device or account the package came from.
- **Communication party**, per conversation and per message: whether the owner participated.

Example: Katrina's phone backup is a second-party source containing owner–Katrina communications and third-party communications.

## 8. Explicit naming

- Each package records:
  - the device holder as a named person;
  - device identifier, platform and source party;
  - acquisition date and method.
- Each message records:
  - the sender and each recipient as named persons, plus their raw identifiers;
  - the communication party.
- Never write "me", "them", "other" or "receiver".
- Unresolved identities are written `unresolved: <raw id>`, never guessed.
- Native sent/received flags are relative to the device holder and must be converted using the device holder. On Katrina's phone, "sent" means Katrina sent it; there is no fake owner speaker.

## 9. Device handling

- Per package, record the device identifier, platform, export tool and format, holder, and acquisition.
- The holder is resolved by the Oct 15 rule (`source-perspective.ts`):
  - a confirmed person's device number means that person;
  - any other number, or an account export with no number, means the owner;
  - screenshots are decided per item;
  - path names are never proof.
- Separate devices or export forms are separate packages.
- Each device's timezone and clock is kept.
- Conflicts are escalated; otherwise values are inferred.

## 10. Processing (reaffirmed)

- Go orchestrates every step through Temporal. The implementation language of each step is free.
- The orchestrator picks the parser, template and schema; the owner does not pick from a form.
- DuckDB templates do text extraction, on the dedicated DuckDB 2.0 server.
- SMS XML uses streaming SBV.
- Embedded base64, attachments and created works go to a separate Activity.
- Python handles model extraction.
- There are no arbitrary size caps, and files stream.
- Routes and entry points are documented from docstrings.
- The UI is the dark nine-card workspace, with real data, no placeholders and no separate Datasets.

## Consequences

- The deployed workbench (b9656029) conflicted with sections 1–3.
- The logical-units model needs a container layer, and `IntakeUnitWorkflow` must be registered on the worker.
- Normalization contracts must carry named parties and labels.
- The `AGENTS.md` "second-party" wording and the UI's "Acquired third party" label should be updated.

## Addendum (owner, 2026-10-30)

The Propria Intelligence Workspace Dashboard image is the visual direction. It is a dark nine-card Unit Workspace with these cards:
- Source Package
- Metadata
- Provenance
- Conversation/Viewer
- RAGFlow Chunks
- Timeline
- Claims & Knowledge
- Graph Relationships
- Activity/Workflow

Its sidebar lists Workspace, Sources, RAGFlow, Timeline, Graph, Claims, Search, Exports, Settings and Help. Every card is backed by real data, with no placeholders.

Follow-up pipeline audit and plan: Docstore `document:s44rc56ttpvnah2sxhbx`, Engram `conv_w2J0CGv3wpm-W0uaH9Mra`.

## Amendment (owner, 2026-10-31): owner-directed move

The owner may move a selected file, package or container to its home in the case vault. Each file is copied, the copy is verified, and only then is the old copy deleted. A failed verify stops the move, keeps the old copy and shows the error. Marks, manifests and package membership follow the files to their new paths. This replaces the "refuses to split, move or delete marked members" rule in section 3 for this move only, and the section 5 placement step becomes this move. Dev mode is removed (root `AGENTS.md`, 2026-10-31).

## Amendment (owner, 2026-11-04): Container Studio

Plan of record: `docs/planning/container-studio-20261104/PLAN.html`.

- **Section 1.** A container is the whole logical group of one export as it arrived: archives, extracted trees and sibling representations (for example `+number.zip`, `.txt`, `.pdf` and the `- Contact/` folder) even when they were scattered. A package may be files, ZIP entries, or a record range inside a shared JSON (for example one Snapchat counterpart in `chat_history.json`). Pieces scattered across `vault/v1` are reassembled on evidence and moved into one Case Vault folder; in the Case Vault a container never spans folders.
- **Section 4.** Manifests live in the container's own `.propria/` folder: `container.yaml`, `manifest.json`, `inventory.parquet`, `verification.json`, `transfer-receipt.json` and `packages/<id>/`. This replaces `<name>.propria.json` beside the files.
- **Section 5 placement.** Containers live at `casevault/containers/<type>/<subtype>/<container folder>/` with `compressed/`, `uncompressed/` and `.propria/`. `SourceCorpus/` is renamed `containers/`.
