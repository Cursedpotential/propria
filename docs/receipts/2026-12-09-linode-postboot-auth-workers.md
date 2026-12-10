# Linode post-boot native worker and Exchange acceptance — December 9, 2026

**Passed at 20:27:49 UTC (3:27:49 p.m. America/New_York).** The existing NIM relay returned its model catalog, and the native Holdings tools browsed and read an existing Exchange README through the original ContextForge and Filestash configuration.

## Boot identity

| Field | Verified value |
| --- | --- |
| Kernel | `7.0.0-44-generic` |
| Boot ID | `64342255-e50d-4221-8225-3d694b39c316` |
| Acceptance time | `2026-12-09T20:27:49.536259+00:00` |

The receipt writer read the actual boot ID and kernel and required them to match the coordinated reboot before saving the evidence.

## NIM relay

Inside `propria-devbox-devbox-1`, the original loopback relay answered `GET http://127.0.0.1:4446/v1/models` with **HTTP 200 and 33 models**. No inference request was made. The relay's deployment and exact source-runtime evidence remain in the [relay audit](2026-12-09-linode-relay-audit.md).

## Native Exchange browse/read

The verifier logged into the existing ContextForge instance at its local target endpoint, used virtual server `fe850a62acf4458eb6d6b966ae888bbf` (`holdings-read`), and called the retained native Filestash tools. The existing gateway `holdings-filestash` used its original stored credential and stable upstream `https://filestash.tilapia-skilift.ts.net/sse`.

| Operation | Result |
| --- | --- |
| `holdings-filestash-ls` on the existing README's parent directory | HTTP 200, no JSON-RPC or tool error |
| `holdings-filestash-cat` on the existing README | HTTP 200, no JSON-RPC or tool error |
| Bytes read | **1,383** |
| SHA-256 | `8af5c2358689238ce8147aacc56bb11556d1c4735066eff64b884210dd5b4a5e` |
| Comparison with restored host file | Exact byte length and SHA-256 match |
| Native session logout | HTTP 200 |

Existing file:

```text
/Probata exchange/ai-scoped-retrieval-20261007-750eecb1/modules/Probata/probata/server/api/README.md
```

The verifier selected an existing world-readable README outside private/inflight paths. It reported only the path, byte count, hash, and result flags; no file contents were printed and no test file was created.

The first post-boot invocation returned a relay connection error and no Exchange tool result. Subsequent read-only diagnostics confirmed the NIM listener, ContextForge health endpoint, and native login/logout. The single scoped retry then produced the successful results above. This verifier made no configuration changes between attempts.

## Evidence and limits

Sanitized machine-readable evidence: `/data/probata/migration-20261209/nim-relay/postboot-acceptance.json`. The existing `native-holdings-acceptance.json` in the same directory now points to this result while retaining the earlier B2 and pre-boot observations.

The earlier B2 native read remains verified and was not repeated. The source Desktop SMB mount was already unavailable and remains separately deferred. This receipt verifies ContextForge's local native session and its stable private Filestash upstream; the deployment owner records public/private ingress acceptance separately.

No credentials, authorization rules, gateway IDs, service configuration, public DNS, or application data were changed by these checks.
