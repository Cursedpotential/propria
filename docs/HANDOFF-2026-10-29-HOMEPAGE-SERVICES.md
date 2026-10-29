# Homepage service reconciliation — 2026-10-29

Byline: Codex. Owner request: update the deployed portal, preserve working tiles and styling, verify live service URLs, deploy without creating parallel services.

## Source and scope

Coolify application `tvnv932wjspjd6xj8uvb2r0f` (`propria-portal`), server ovh-app `100.72.169.40`. Baseline finished deployment `lnlkl9jc9ddgkw4jmgagjvhb`, source commit `37151cc8902115e6dbff9ef2f0fdc9c3ab027af7`. The host directories `/data/dashboards/homepage*` are retired; active configuration is image-baked under `/app/config`. Main contained stale trial-host bindings and disabled navigation; the release restores the exact deployed portal baseline before applying the tile changes.

Release commit `e59c315ffe28cde3a07182d869c0e707d4f5edb0`, branch `codex/homepage-services-20261029`. Coolify branch and commit pin independently verified. First deployment `sjfjzay1bx1hgocmxbepnlls` was cancelled because the old explicit commit pin remained; corrected deployment `clfeby1fvvcw5tcrokfhbcmf` is the intended release.

## Changes

- Remove pgAdmin and DbGate from the tailnet portal: both lack running containers and their HTTPS service names return 502.
- Replace stopped Portkey (also HTTPS 502) with LiteLLM at `https://litellm.tilapia-skilift.ts.net/ui/`.
- Add the same LiteLLM link to the public portal, explicitly labeled Tailscale access required. No new public LiteLLM route is created.
- LiteLLM site monitor: `http://100.72.169.40:4110/health/liveliness` (200).
- All retained tile mappings compare identical to the extracted production baseline. Shared CSS, JavaScript, settings, bookmarks, widgets and Docker configuration compare identical after newline normalization. Portal compose preserves original-host bindings and both existing instances.

## Verification

Predeployment audit: 44 distinct live configured hrefs plus LiteLLM. All HTTPS certificates verified. All other internal tailnet links returned 200 or an expected authentication response: ContextForge and Kasm 401; claude.ai 403 through unauthenticated curl. All 15 public application routes lead to Authentik login; this proves the gate, not authenticated backend journeys. LiteLLM `/ui/` returns 200 directly, while `/ui` redirects to unreachable HTTP: preserve the trailing slash.

YAML parsing passed for both service definitions. Semantic comparison proved exactly three tailnet removals, one replacement/addition, one public addition, and no retained tile changes.

Browser connector unavailable (Browser not connected); visual browser acceptance and authenticated public application journeys are unverified.

Final deployment and served-content checks are recorded in the completion receipt below.

## Completion receipt

Coolify deployment `clfeby1fvvcw5tcrokfhbcmf` finished successfully, fetching exact release commit `e59c315ffe28cde3a07182d869c0e707d4f5edb0`. Both existing portal instances were replaced in place and report healthy, with suffix `20261029T190122`. Exactly two portal containers remain. No other service was reconfigured, deployed, started or stopped by this task.

Live HTTPS tailnet `/api/revalidate` returned `revalidated:true`; `/api/services` returns 37 unique tile names with LiteLLM's exact `/ui/` URL and none of Portkey, pgAdmin or DbGate. Rendered homepage HTML independently contains LiteLLM and excludes those three names. Public instance checked on its existing tailnet-bound :3012: revalidation succeeded and its served API returns 27 unique tile names including LiteLLM. External public homepage returns HTTP 302 to the existing Authentik authorization endpoint. No authenticated public browser acceptance is claimed.

Audit evidence is preserved at `C:/Users/matts/.codex/.chatgpt-projects/g-p-6971ce4671e881918fad1404ed4cda3a/live-link-audit.json`, with extracted production configuration in `portal-baseline/` and served API readbacks `homepage-after.json` / `public-live-check.txt` in that workspace. An initial attempted CSS URL returned 404; exact styling preservation is checked from image configuration hashes instead.
