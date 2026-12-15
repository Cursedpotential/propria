# Court Filing System release on the VPS

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

| Field | State |
|---|---|
| DEAD | The workstation marketplace recorded a path to the former release location. It is disabled. |
| PIVOTED | The verified Court Filing System 1.1.0 release is hosted on the OVH application VPS behind the existing owner-only Legal Work Desk route. |
| RULINGS | Host the existing forms and templates release on the VPS. |
| UNCOMMITTED | None from the release hosting work. The local release remains available as a recovery copy. |
| BLOCKED ON OWNER | None. |

## Live evidence

- [Court Filing System](https://legal.int.mitechconsult.com/court-filing-system/) links to the original Start Here guide, the SCAO catalog, the editable template catalog and the release ZIP. The root, Start Here, form catalog and motion template returned HTTPS 200 from the owner workstation.
- [Hosted ZIP](https://legal.int.mitechconsult.com/court-filing-system/court-filing-system-1.1.0.zip) downloaded at 1,202,220 bytes. Its SHA-256 matches the saved release checksum `3fae7fded86ed1638d8e321d2948e528c222308cdcef5f1abdb2474aeac6149a`. The web root contains the packaged release and its checksum. The local official-form cache is outside the shipped package.
- A different Tailnet peer received HTTP 403 for both the root and the release ZIP. The proxy reuses the existing Legal Work Desk owner and Tailnet middleware.

## Restore and find

Coolify service `ikn8qpndtzkxp8abrcqtihmq` runs the static HTTP service on OVH-app. Restore the verified ZIP and extracted files under `/data/probata/volumes/court-filing-system/1.1.0`. The [deployment](../../deploy/court-filing-system.yaml) serves that path read-only. The [landing page](../../deploy/court-filing-system-index.html) and [existing-proxy route](../../../../docs/planning/routing-auth-plan-20261129/traefik/propria-court-filing-system.yaml) are version-controlled. The original 1.1.0 ZIP remains in the workstation release folder.
