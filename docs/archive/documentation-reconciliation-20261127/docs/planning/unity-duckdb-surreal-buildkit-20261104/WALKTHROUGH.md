# Acceptance walkthrough: one messy export

All names, content, IDs and counts in this example are synthetic. The checked-in native-export fixture exercises the actual detector's JSON enumeration. The full scattered archive/duplicate/placement scenario below is the future acceptance specification, not a claim it has already run.

## The mess

```text
incoming/downloads/chatgpt-export.zip
incoming/unpacked/export/conversations.json
incoming/unpacked/export/chat.html
incoming/unpacked/export/note.txt
old-backups/conversations-copy.json
unsorted/renamed-note.txt
incoming/unpacked/export/unrelated-invoice.txt
```

The JSON has two conversations and five message nodes, including one alternate assistant branch. The ZIP and backup hold the same JSON bytes. The renamed note is byte-identical to note.txt. A native message also references missing.txt, which is absent. The invoice is unrelated. Attachment metadata in the synthetic fixture is illustrative and must be reconciled with actual provider format samples during B2.

## 1. Discovery in place

List the selected roots and persist every occurrence with original locator, storage version/observation and checksum status. Register appropriate existing source roots as external volumes; put detailed file records in Unity-registered inventory tables. Do not rename or move anything during discovery. No checksum prerequisite blocks initial context.

Visible result: seven physical occurrences plus archive-member observations, with explicit coverage and unknowns. Count archive members separately from outer files.

## 2. Recognition and grouping

Run the existing content detector through the Unity reader and byte opener. Propose a logical export container and conversation packages/record ranges. Keep representations separately traceable. Preserve the whole JSON and ZIP. The current detector emits record pointers rather than splitting JSON files.

Visible result: two conversation candidates with reasons and exact pointers; unrelated/unclassified files remain visible. Do not assign the invoice just because it shares a parent folder.

## 3. Reconcile duplicates and attachments

DuckDB compares inventory rows, hashes, native identifiers, manifests and references. Hash verification proves identical JSON/note bytes; native-reference matching establishes which message uses the note. Names alone remain candidates. Missing.txt is recorded as missing with searched scope, not invented or dropped.

Visible result: linked duplicate occurrences, a supported attachment link, and one unresolved native reference. No duplicate source occurrence is erased.

## 4. Normalize available content

Pin the input membership/source versions. Stream the native parser, preserve all five message nodes including the alternate branch, original roles/timestamps/metadata/parts, and complete conversation navigation. Publish an append/versioned batch with exact source pointers and a completed manifest. Repeated exports add occurrences or observed versions without duplicating logical messages.

Visible result: two conversations and five logical messages for the selected fixture, with occurrence counts explained by the representations actually verified. Text is usable even though missing.txt is unresolved. A four-message output that silently dropped the alternate branch fails acceptance.

## 5. Surreal and the owner journey

Consume the completed batch with deterministic record/edge IDs and an applied-batch receipt. Find the export in the current Workbench, open the selected message in its full conversation/branch, inspect attachment status, and open the exact original member/record. Semantic domains may overlap without splitting the original container.

Visible result: the full source-reading journey works. No embeddings or larger memory-framework selection is required. AI-generated statements remain attributed context rather than established facts/evidence.

## 6. Plan the home

```text
casevault/containers/ai-chats/chatgpt/<container-folder>/
    compressed/chatgpt-export.zip
    uncompressed/conversations.json
    uncompressed/chat.html
    uncompressed/note.txt
    .propria/container.yaml
    .propria/manifest.json
    .propria/inventory.parquet
    .propria/verification.json
    .propria/transfer-receipt.json
    .propria/packages/<package-id>/
```

Each duplicate occurrence gets an explicit destination/retention disposition. The unrelated invoice receives a separate classification. The table-storage root is outside this source volume. A graph association is not a physical destination.

## 7. Execute only the concrete selected plan

Resolve the same membership/plan revision; copy each exact version; independently verify destination bytes; publish location history and manifest revision; read back the receipt. Existing paths remain recorded. Stable IDs and source navigation survive. Source retirement/quarantine is explicitly separate; no deletion behavior is supplied here.

Visible result: placed and verified, normalized batch published, Surreal applied, one attachment still unresolved. Placement is not evidence promotion and does not manufacture completeness.

## Failure exercises

Interrupt after normalized-table commit, during Surreal projection, and after destination copy. Resume each operation and compare logical identities/counts and receipts. Change a source version after planning and require a stale-plan result. Seed a different-byte destination collision and require preservation of both existing source and destination. These are real future integration checks, not claims made by the synthetic detector preview.
