# OVH retirement and remaining consumers | December 18, 2026

The owner retired OVH App and OVH Files as deployment targets. This audit distinguishes the running legacy services from current callers so data and live routes can be moved without a blind retirement.

## Verified replacements

- Coolify private DNS and its existing Tailscale service both reached the Hetzner controller. Authenticated API requests through both returned the actual managed Filestash application. The OVH loopback relay to the retired IONOS controller was stopped. Its OVH service advertisement and approval were withdrawn. The old Traefik rule was archived with a digest outside the live watched directory. Its previous dashboard listener was loopback-only and did not answer a health request.
- Marmot moved into Git-backed Coolify on Linode with its existing Linode PostgreSQL. Existing admin login and authenticated catalog search passed at `marmot.int.mitechconsult.com`. The catalog remains empty and the old app is stopped. TASK-330 and Engram conv_71d-RImJTNaEwilVLSkGd carry the verification.
- Nine unattached ContextForge REST tools with direct OVH Files URLs were disabled through the API. The active storage MCP independently listed Google Drive. Two visible private Holdings tools already dispatch to Linode through `holdings.int.mitechconsult.com` and have an obsolete OVH base field. The attempted API update left that field unchanged and preserved the real URL. Historical SQL results that match base URL do not establish live request routing.
- All 27 Coolify applications registered on the two OVH hosts already had automatic deployment disabled when inspected. The old Tailscale service approval was withdrawn after confirming the Hetzner application API still responds through that service name.

Court Filing System moved to Hetzner Coolify deployment `vssbvri6tzqjpcribo7akuje`. The same public MCP and existing gateway resource read PC 556 and inspected its official fillable PDF. Both authoritative private resolvers now return Hetzner and the ordinary private document URL returned 200. The existing four drafts were copied with matching digests and source permissions. The old OVH service is exited. The internal gateway uses the existing Docker proxy name and the scoped Court MCP handler. The effective allowlist contains the verified current ContextForge peer address. Recheck its address after replacing the gateway container.

## Actual residuals

| Consumer | Verified state | Migration requirement |
|---|---|---|
| Legal Work Desk and editor | Actual private web address returned HTTP 200 from OVH App. Five running components, three persisted workspace files totaling 660,694 bytes, and legacy Office and records settings. The active Compose source still names OVH Files for the older records API. | Preserve the live workspace and auth. Verify the editor and records callers before stopping the existing service. |
| Spacedrive | Current private hostname reaches OVH Files. Existing owner sign-in evidence and protected RPC traffic. | Replace the native Holdings dependency and verify real owner workflow. The intended Linode Holdings owner search currently returns 503. |
| Proffer and Intake callbacks | Current Linode worker still points legacy placement and raw-preview callbacks to refused OVH Files port 8091. | Reconcile live callers with the unified Platform API under TASK-299. The old placement path on the new host returns SPA HTML, so changing only the host does not restore it. |
| OVH data and historical services | Legacy PostgreSQL, archive, proxy, and storage resources still exist. | Verify real consumers and authoritative data copies before a separate retirement. |

See TASK-308 for OVH exit and TASK-299 for placement and raw-preview integration.
