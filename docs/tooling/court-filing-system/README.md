# Hosted Court Filing System

Open the [private ChatGPT plugin](https://chatgpt.com/plugins/plugins_6b2185db18b08191bd67c3fcb76cb9d3) and authorize its Court Filing System connection through Logto. Other MCP clients use the [named ContextForge endpoint](https://court-filing-system.mcp.mitechconsult.com/mcp). Template and generated PDF links open in the [owner library](https://court-filing-system.int.mitechconsult.com/) over Tailscale.

Search by form number or title. Inspect the official PDF to identify its fields and the exact source hash. Send the approved field values and source hash to the draft tool, then open and review the resulting PDF. The runtime reuses the release's five SCAO index groups, current-revision acquisition and PDF renderer. Authored templates remain individually available.

## Deployment

The same OVH Coolify service `ikn8qpndtzkxp8abrcqtihmq` runs the Python MCP SDK and mounts the verified 1.1.0 release read-only. Its private drafts mount is `/data/probata/volumes/court-filing-system/drafts`. Source PDFs, populated field values, and case documents are excluded from the plugin archive and Git. The VPS uses temporary files for each official acquisition. The owner library serves completed draft PDFs from the private mount.

Build the [Court Filing System Dockerfile](../../../modules/Legal-desktop/deploy/court-filing-system.Dockerfile) on OVH with the [server adapter](../../../modules/Legal-desktop/deploy/court-filing-system-mcp.py) in its build context. The [service compose](../../../modules/Legal-desktop/deploy/court-filing-system.yaml) uses the tagged local image. The OVH [route](../../planning/routing-auth-plan-20261129/traefik/propria-court-filing-system.yaml) limits the upstream MCP transport to the Hetzner gateway and gives the browser its own owner-only hostname.

ContextForge gateway `c0bcfdbe1435448d8ddccc18eaca6c71` feeds team-scoped virtual server `6cd43b0671904f1e8788d206f52e3e6f`. Its four tools search forms, find templates, inspect the current PDF, and create a draft. The Hetzner [named route](../../../modules/Probata/probata/deploy/hetzner/proxy/court-filing-system-mcp.yaml) advertises the existing Logto issuer. Logto resource `7ja1yclezzzstvr0k0htb` assigns `mcp:access` to the existing owner-only Propria MCP access role.

The private plugin release `splugrel_6b218827babc81919aa01d85414a6d85` uses the verified 1.1.0 ZIP as its base. Overlay this directory's `plugin.json`, `.app.json`, and `skills/` on its inner plugin directory to rebuild the hosted 1.1.3 archive, then update the existing private plugin. The original 1.1.0 ZIP and its checksum are available from the owner library.

The hosted package references ChatGPT's registered Court Filing System connector, `asdk_app_6b2187fe38488191b1841c9c588884cc`. Its discovered Logto configuration uses CIMD and the exact Court Filing System resource audience. The portable `mcp.json` is available separately for direct MCP clients. The 1.1.2 portable-only listing directed tool use to Codex Desktop. [OpenAI registered MCP setup](https://developers.openai.com/plugins/build/plugins#create-and-test-a-plugin-locally-with-an-mcp-server)

## ChatGPT authorization

Keep the Court Filing System resource's existing mcp:access scope in Logto's CIMD consent list. ContextForge uses the same private two-identity team on the virtual server, gateway and all four tools. Machine-token access alone will miss failures in the interactive login. After changing this configuration, connect the app in ChatGPT, reload the plugin page, check the granted scope and run search_forms with PC 556 through the connected app.

On December 16 the failed authorization code and refresh exchanges lacked the email claim in the Logto custom claims record. The gateway returned 401. The successful exchange after the repair included the account email. ChatGPT retained Connected on reload and the Primary connection reported mcp:access. The connected app returned PC 556, inspected 110 fields with the same official PDF hash recorded below, and found both motion templates. The machine client also returned PC 556. Anonymous and invalid credentials received 401. No draft or filing was created during this repair.

## Live verification

- Both authoritative DNS servers resolve the owner library to OVH. The library and an original motion template returned HTTP 200 from the owner workstation. The named MCP route advertises Logto and returns HTTP 401 for an anonymous request.
- Through the public named endpoint and authenticated ContextForge owner identity, form lookup returned PC 556, template lookup returned the motion, and inspection fetched the [official PC 556 revision 3/25 PDF](https://www.courts.michigan.gov/4a41cc/siteassets/forms/scao-approved/pc556.pdf). The live PDF SHA-256 was `61b89c54e6b0007eb355d5e9f21f4e2df6025868680ae27fee69c698cc9d8b20`. This catalog entry carries no pre-pinned PDF payload hash.
- The draft used the published Genesee court address. The downloaded PDF hash `304d7e8844958050193d1bade49b4abd3b2c227e4d15482eb443eb191c249a94` matched the MCP response. The VPS confirmed the values at the correct PDF field coordinates and a three-page result. A different Tailscale peer received HTTP 403 for the draft. [Genesee County Probate Court packet](https://cms2.revize.com/revize/geneseecountyprobatecourt/Documents/Forms/Small%20Estates/Small%20Estate%20Packet%20-%20Early%202024%20DOD.pdf#page=1)
