# Filestash permanent ingress investigation

## DEAD

The public portal still points this service at the unavailable Keycloak sign-in. Its current authentication flow cannot be used as the target.

## PIVOTED

TASK-68 was reopened for one sign-in and direct Filestash access to B2 and Google Drive. The accepted canary used OpenList-backed DAV. It is retained live while the direct provider implementation is prepared.

## RULINGS

Reuse the existing managed Filestash service and pinned supported capabilities. Keep automatic provider sessions behind the authenticated ingress. Lane C owns direct providers and the service runtime inputs. Lane D owns ingress coordination.

## UNCOMMITTED

There are no ingress or provider configuration changes from this investigation.

## BLOCKED ON OWNER

The existing shared proxy configuration would change multiple applications if deployed. Agree on the scoped Logto auth deployment and protected origin with the current TASK-35 and TASK-68 writers before applying the permanent cutover.

## VPS evidence

- The existing managed Filestash service `rde5k1xdda3q5fb73o8r9if5` on ovh-app reports upstream revision `8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551`.
- Its tailnet HTTPS `/api/session` returned Filestash HTTP 403 on both GET and POST. Direct GET using the configured raw tailnet address returned the expected unauthenticated HTTP 401. The live `general.host` is the raw address. The pinned HostGuard compares the incoming host against that one configured host.
- The deployed `filestash-public` router points at the shared `oauth2-forwardauth` configuration. The running proxy uses `keycloak-oidc`, the `id.int.mitechconsult.com` issuer, and the homepage callback. The canonical `deploy/oauth2-proxy.yaml` already describes Logto. That revision is absent from the running shared proxy.
- The pinned stock build includes free passthrough `direct` and does not bundle its proxy-header or OpenID authentication plugins. The stock native Google Drive adapter requests broad Drive OAuth and uses `general.host` for its callback. A permanent scoped Drive session requires the provider lane's managed connection.

## Resumption

Agree on one canonical HTTPS origin and an isolated Logto OAuth proxy configuration in front of the existing Filestash service. Reuse the supported proxy image and keep the shared portal proxy outside this change. Keep the raw Filestash origin unreachable from user devices before enabling direct passthrough. Coordinate the existing broker route before closing its direct port. Verify a real owner sign-in and direct B2 and Drive list/open, rejection of a separate caller, and rollback. The [TASK-68 evidence](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) contains the live findings.
