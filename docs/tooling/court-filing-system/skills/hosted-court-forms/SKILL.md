---
name: hosted-court-forms
description: Find Michigan SCAO forms and editable court templates, inspect a current official PDF, and create a private filled draft using the Court Filing System connection.
---

Use the Court Filing System MCP connection for hosted form and template work.

1. To browse or select documents, call search_forms with an empty query to open the interactive document picker. Let the user preview pages and share a selection. For text-only clients, offer the [private library](https://court-filing-system.int.mitechconsult.com/) and direct official URLs. Use `search_forms` with a SCAO form number or title words. Return the matching title, official source, and revision. The bundled catalog covers Probate, Friend of the Court, Michigan Court, combined civil and domestic-relations, and Circuit Court indexes. Use the Michigan Courts forms index for forms outside this catalog.
2. Use `find_templates` to locate the original editable templates. Open the returned links on Tailscale. Use an official SCAO form when the selected workflow calls for one.
3. Use `inspect_form` before drafting. It checks the current Michigan Courts index and reads the official PDF fields. Preserve the form number, revision, and source SHA-256.
4. Match only owner-supplied values to the exact PDF field names. Resolve ambiguous values or mappings with the owner. Leave signing fields for the signer.
5. Use `fill_form` with the inspected source SHA-256 and the reviewed mapping. Return the private PDF link with the form number and revision. The owner opens and reviews the draft on Tailscale.

For local packet work, use the packaged workflow skills. The hosted connection provides form and template search, PDF inspection, and PDF draft generation.
