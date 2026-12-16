# Gateway and normalized timeline · December 16

## DEAD
The Linode gateway is stopped. Its database is recovery material. Restarting it would fork new writes.

## PIVOTED
LiteLLM now runs on Hetzner. The Platform API and Proffer worker read the same project gateway URL. See [configuration](../../config/README.md).

## RULINGS
Use a single normalized timeline with source labels. Retain separate RAW records. Centralize shared settings. An application settings page remains a possible v2 feature.

## UNCOMMITTED
Unrelated shared checkout work remains outside this change. Verify origin/main before working from the local checkout.

## BLOCKED ON OWNER
None for the delivered timeline. No change to default model selection.

## Evidence and next steps
TASK-21. The Hetzner migration matched row counts across 117 tables at transfer. Protected recovery files remain on the host under /data/probata/migration/litellm-20261216. Model enumeration, a 2048-dimensional embedding and nemotron-fast chat succeeded. Investigate the upstream default model 503 separately.

API 6qz82ajoiekeviibdifmn8ud and worker pdxzjgxlljm3q74zdpqxfqi8 deployed 09cef365c. Temporary build zram was removed. The [timeline contract](../specifications/platform-api-spec.md) returned 200 ordered distinct IDs over two pages. The browser initially served old assets. Reloading /sbv/ showed the normalized timeline, SMS line labels, expandable source details and working next and previous controls. Check HTML cache behavior on the next release.

099d34cbd follows that deployment. Refresh installed clients before claiming live launcher coverage. The expanded configuration check rejected eight old lines across five files and accepted the revised files on the devbox. Diff checks leave historical issues outside changed lines unexamined. Review local bindings with matching shared names by resource and access scope before consolidation. Coolify inventory excludes host files and embedded defaults.

Engram conv__t92eWprM1H9bW4scAwDX.
