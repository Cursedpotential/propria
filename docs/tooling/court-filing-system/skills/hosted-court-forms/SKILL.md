---
name: hosted-court-forms
description: Browse Michigan court workflows, SCAO forms, editable templates, ledgers and filing guides. Inspect current PDF fields and save a private editable draft on explicit request.
---

Use the Court Filing System MCP connection. For a workflow, start with its title in `search_forms`. The picker filters by document type. Search returns separate forms, templates and guides. The total counts forms only. Narrow a broad query or use the picker for the full library.

For a guide use `browse_documents` with the returned kind and ID. Read page 1 first. Each PAGE response has a part count and digest before its JSON. Collect parts from zero in order, check the digest stays the same and continue through the page count. A workflow shows its jurisdiction, review date, conditions, document relationships and source links. Keep official requirements distinct from plugin recommendations. Check current authorities before relying on archived guidance. Preview linked forms and the motion template, then return to the workflow. Use **Update chat selection** to share selected items.

1. To browse or select documents, call search_forms with an empty query to open the interactive document picker. Let the user preview pages and share a selection. For text-only clients, offer the [private library](https://court-filing-system.int.mitechconsult.com/) and direct official URLs. Use `search_forms` with a SCAO form number or title words. Return the matching title, official source, and revision. The bundled catalog covers Probate, Friend of the Court, Michigan Court, combined civil and domestic-relations, and Circuit Court indexes. Use the Michigan Courts forms index for forms outside this catalog.
2. Use `find_templates` to locate the original editable templates. Open the returned links on Tailscale. Use an official SCAO form when the selected workflow calls for one.
3. Use `inspect_form` before drafting. It checks the current Michigan Courts index and reads the official PDF fields. Preserve the form number, revision, and source SHA-256.
4. Match only owner-supplied values to the exact PDF field names. Resolve ambiguous values or mappings with the owner. Leave signing fields for the signer.
5. Use `fill_form` to save the reviewed field values when the owner asks to draft the form. Supply the inspected source SHA-256. Return the private editor link with the form number and revision. The owner opens it over Tailscale, reviews the saved values, and can choose **Save new revision** to preserve changes. The owner chooses **Package unsigned PDF** for a saved revision when ready to produce a PDF.

For editable packets use the packaged workflow skills and the original scripts in an environment with access to the selected packet. Read the corresponding command guide for scan, validation, ordering, packaging or storage. Opening a guide runs no command. Report execution only with its actual result. Keep editable sources and require explicit packaging before generating packet PDFs. No signing, filing or service.
