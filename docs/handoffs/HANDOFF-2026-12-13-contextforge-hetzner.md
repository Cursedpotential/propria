# ContextForge on Hetzner

Session: 01a26bdf-26be-7683-a49d-9f688f46533f · 2026-12-13

## DEAD

The Linode ContextForge process was stopped after final capture. Its source database, process configuration and image are retained. The Linode shared MCP runtime continues to run its installed tools.

## PIVOTED

The existing public Hetzner proxy now forwards to the ContextForge container on Hetzner. Both private DNS resolvers serve the same Hetzner address for the existing admin hostname. People Discovery still runs in the shared MCP container on Linode.

## RULINGS

Confirm any future rotation directly with Matt before applying it. The copied gateway continues using the already-rotated signing key, Basic Auth password and bootstrap default. The existing administrator account password, credential-encryption key, and SSO client secret were retained. The Hetzner database uses its own pre-provisioned gateway login.

## UNCOMMITTED

Application state, the protected environment file, and encrypted PostgreSQL migration artifacts are outside Git. The attached source definitions are the deployed runtime and routing shapes. No previous snapshot or recovered database was deleted.

## BLOCKED ON OWNER

A fresh interactive sign-in in each separate MCP client was outside the readback. Existing clients can load refreshed credentials from their configured environment. The running gateway still uses the transferred 1.1.2 build. The separate gateway version and Web UI upgrades remain open.

## Readback

- The final PostgreSQL custom-format dump matched on Linode and Hetzner. ContextForge opened the restored dedicated database on Hetzner. An authenticated read returned 14 active virtual servers and 18 active upstream gateways before adding the People Discovery virtual server.
- The first restore was preserved after target bind directory permissions prevented startup. The final capture restored after applying the original mount ownership and permissions. Hetzner is the live writer. Linode's old gateway remains stopped.
- The public Think route returned 401 anonymously. The already-connected Unified Thinking cloud connector read back existing graph `197434497632472584e54b6b149d8c0f`.
- Both existing CoreDNS apps deployed revision `ac5a13825` and returned the Hetzner address. The existing private admin health endpoint returned 200.
- The owner-private People Discovery route served the actual app HTML through ContextForge and read the existing Linode source, its original bytes by SHA-256 and the saved note history. An anonymous request was denied. This was a protocol readback. An interactive browser-app session and live Drive/S3 intake remain unverified.
- Refreshed the local ContextForge CLI key and password references, the two stored client tokens and the existing Windows user token. Both stored tokens returned HTTP 200 on the live gateway. The Platform API's unused shared Basic Auth alias was updated in its file for its next ordinary reload. No Platform API restart was performed.

- Active configuration checks found no remaining old signing-key material or old-signed client tokens on either host or in the sampled active local settings. Two saved client tokens retained their existing claims and expiry and returned HTTP 200 through the Hetzner gateway. The relevant Windows user environment value was updated.
- The existing Coolify gateway kept its registry ID, owner, visibility and tool associations. Its old host-local alias was unreachable from the moved gateway. The Hetzner service address now serves the same public alias, where a real authenticated server-list call returned Hetzner. The desktop Coolify connector returned an internal error, while the underlying HTTPS MCP endpoint passed.

## Files and service identity

- [Hetzner Compose definition](../../modules/Probata/probata/deploy/hetzner/contextforge.yaml)
- [Gateway ingress and private admin](../../modules/Probata/probata/deploy/hetzner/proxy/mcp-contextforge.yaml)
- [People Discovery private route](../../modules/Probata/probata/deploy/hetzner/proxy/people-discovery.yaml)
- [Migration record](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319)
