# Hosted Court Filing System

Open the [private ChatGPT plugin](https://chatgpt.com/plugins/plugins_6b2185db18b08191bd67c3fcb76cb9d3) and authorize its Court Filing System connection through Logto. Other MCP clients use the [named ContextForge endpoint](https://court-filing-system.mcp.mitechconsult.com/mcp). Template, editable draft and generated PDF links open in the [owner library](https://court-filing-system.int.mitechconsult.com/) over Tailscale.

## Editable forms

Search by form number or title, then call `inspect_form` for the official PDF fields and the exact source hash. Call `fill_form` with that hash and the owner's field values. It saves an editable JSON draft and returns the private editor link. The saved draft records its field values, official acquisition receipt and source identity. Keep the editor link to reopen that saved version.

Open the editor over Tailscale. Use **Save new revision** to preserve the edited fields in a new draft linked to its predecessor. Use **Previous revision** to reopen the earlier version. Once the values are saved, choose **Package unsigned PDF** to render that revision, then **Download unsigned PDF**. The package uses the official blank preserved at acquisition and checks its SHA-256 against the draft receipt. Previous PDF-only links remain available. The installed multi-document packet commands retain their own workflow and case storage requirements.

The picker reads the mounted 1.1.0 catalog. Use **Document type** to limit results to 640 forms, 17 templates, 25 workflows, 17 references, seven original skills, five command guides, three ledger templates, the maintenance agent or the manifest schema. Search for **parenting time**, open **Parenting Time motion**, and choose **Preview motion template** or **Preview FOC65**. Return to the workflow using the back button in the preview. The displayed dates, requirements and links come from that release. Check current authorities before acting on the guidance.

Broad MCP searches return summaries of up to 25 forms, matching templates and up to 20 matching guides. An exact form ID returns the detailed index record. The picker searches all 716 entries. Read a guide with its returned kind and ID. The page digest covers the text preview after extraction and formatting. Use the source URL for original bytes.

## Document picker

In ChatGPT choose **Try in chat** on the plugin page and send the prefilled request. Search by form number or title, preview pages, select one or more items, and choose **Update chat selection**. The **Open app in tab** control is on the ChatGPT response. The [private browser](https://court-filing-system.int.mitechconsult.com/) uses the same catalog over Tailscale and offers **Copy selection**. The editable template links and unsigned draft downloads use that private route.

The current catalog has 640 SCAO forms and 17 private templates. The preview fetches official blank PDFs on demand and renders individual pages. Template previews show their text and placeholders. The picker sends selected references to chat only on request. It does not fill, sign or submit a document.

## Deployment

The existing OVH Coolify service ikn8qpndtzkxp8abrcqtihmq runs the Python MCP SDK. The [Compose definition](../../../modules/Legal-desktop/deploy/court-filing-system.yaml) mounts the original 1.1.0 release read-only, private drafts, and the pinned server and UI files. Version ui-1.3.3 contains [server.py](../../../modules/Legal-desktop/deploy/court-filing-system-mcp.py) and [documents.html](../../../modules/Legal-desktop/deploy/court-filing-system-index.html). Release these together through the existing Coolify service. Generated drafts and case materials stay out of Git.

The [OVH upstream route](../../planning/routing-auth-plan-20261129/traefik/propria-court-filing-system.yaml) limits MCP access to the Hetzner gateway and the private browser to the owner peer. The [public named endpoint](../../../modules/Probata/probata/deploy/hetzner/proxy/court-filing-system-mcp.yaml) uses Logto resource 7ja1yclezzzstvr0k0htb. ContextForge gateway c0bcfdbe1435448d8ddccc18eaca6c71 supplies the five team-scoped tools and remote resource ui://court-filing-system/documents-v1.html on virtual server 6cd43b0671904f1e8788d206f52e3e6f.

The private ChatGPT release manifest keeps the original app binding in .app.json and adds the hosted skill to seven installed skills. Refresh the gateway first and compare the named endpoint's tools/list with the server annotations and `fill_form` description. ContextForge's refresh missed annotation-only edits on December 17. Update affected tool metadata while retaining team, visibility and resource bindings. Refresh tools in ChatGPT settings and verify four reads and one write in the connected app. The preview helper reassembles bounded fragments from the same PDF hash. Verify resources/read and the signed-in widget after deployment.

For editable-form acceptance, use an inspected public SCAO form with authorized values. Verify the named MCP response links to the owner editor, the saved JSON reads back, and its PDF URL returns 404 before packaging. Save a revision in the editor and reopen both versions to verify their values and source hash. Package the new revision and compare the downloaded PDF hash and actual field contents with the saved revision. Verify the legacy PDF link and that a non-owner peer receives 403 for editor, editable JSON and PDF routes.

On December 16 the signed-in widget rendered PC 556 page one of three, previewed the Motion template, selected both and confirmed a shared selection. The standalone browser also paged to the second page. No document was filed or drafted during this check.

## ChatGPT authorization

Keep the Court Filing System resource's existing mcp:access scope in Logto's CIMD consent list. ContextForge uses the same private two-identity team on the virtual server, gateway and all five tools. Machine-token access alone will miss failures in the interactive login. After changing this configuration, connect the app in ChatGPT, reload the plugin page, check the granted scope and run search_forms with PC 556 through the connected app.

On December 16 the failed authorization code and refresh exchanges lacked the email claim in the Logto custom claims record. The gateway returned 401. The successful exchange after the repair included the account email. ChatGPT retained Connected on reload and the Primary connection reported mcp:access. The connected app returned PC 556, inspected 110 fields with the same official PDF hash recorded below, and found both motion templates. The machine client also returned PC 556. Anonymous and invalid credentials received 401. No draft or filing was created during this repair.

## Live verification

- Both authoritative DNS servers resolve the owner library to OVH. The library and an original motion template returned HTTP 200 from the owner workstation. The named MCP route advertises Logto and returns HTTP 401 for an anonymous request.
- Through the public named endpoint and authenticated ContextForge owner identity, form lookup returned PC 556, template lookup returned the motion, and inspection fetched the [official PC 556 revision 3/25 PDF](https://www.courts.michigan.gov/4a41cc/siteassets/forms/scao-approved/pc556.pdf). The live PDF SHA-256 was `61b89c54e6b0007eb355d5e9f21f4e2df6025868680ae27fee69c698cc9d8b20`. This catalog entry carries no pre-pinned PDF payload hash.
- The draft used the published Genesee court address. The downloaded PDF hash `304d7e8844958050193d1bade49b4abd3b2c227e4d15482eb443eb191c249a94` matched the MCP response. The VPS confirmed the values at the correct PDF field coordinates and a three-page result. A different Tailscale peer received HTTP 403 for the draft. [Genesee County Probate Court packet](https://cms2.revize.com/revize/geneseecountyprobatecourt/Documents/Forms/Small%20Estates/Small%20Estate%20Packet%20-%20Early%202024%20DOD.pdf#page=1)
