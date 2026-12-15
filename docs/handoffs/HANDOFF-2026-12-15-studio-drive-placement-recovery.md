# Studio Drive placement recovery

Session `01a22d7b-ddf9-7e92-aa5f-d2c962b8573b`. December 15, 2026, Eastern. [TASK-20](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20) · [TASK-25](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-25).

| Field | State |
| --- | --- |
| DEAD | B2 as an active Studio store. |
| PIVOTED | Studio resolves active placements through Salem85 Drive or the configured Linode operational store. A verified recovery can replace the active read location through a receipt tied to the previous immutable placement. |
| RULINGS | “Nothing in studio should point at B-2. I thought we resolved that. I really thought we resolved that.” [Storage decision](../decisions/2026-12-11-google-drive-source-recovery.md). |
| UNCOMMITTED | Existing unrelated edits in the shared workstation checkout. The scoped production changes were published on main. |
| BLOCKED ON OWNER | No user action identified. Ninety-nine historical file placements still need checksum-verified accessible copies. |

The follow-up live inventory across seven Cells reported 2 Drive placements, 20 Linode placements, 99 requiring recovery and 4 unplaced files. Studio offered only Google Drive and Linode roots. Platform deployment `16nmilvpaxmcoyg6eefbhtkr` at `9e43228c9` resolved the approved ChatGPT Package to Drive and returned a recovery-specific 409 for the old Claude Package. The Git subject at `9e43228c9` was carried over from an unrelated deployment script. Its changed paths are the Studio storage changes.

The approved ChatGPT archive in `pkg_b0acbecdf0d6dcf6ec5f3edd` matched the ZIP and member SHA-256 values in the [prior operational recovery receipt](../receipts/2026-12-12-operational-storage-recovery.md). Workbench reopened the stored exact span and rendered the quote. The worker container independently read `conversations.json` from the very same Drive version and matched its original checksum. The historical placement receipt and prior citation pins still identify the original.

The archive worker changes `1dc411e33` and `0d4ec3809` use the verified Studio location for the archive and return the configured provider on the manifest. The first build failed because its pinned base image was missing from the host. The previous protected Linode backup restored the same image after a SHA-256 check. The first live run stopped in member resolution on a separate B2-only root check. Worker deployment `4dstgjtmzijdgqzewgpzghep` at `969f70328` uses the API's verified placement during member resolution and registration. The next run resolved the member and stopped at the Go detector's S3-only client. Worker deployment `ngnicthflbzpdqphztoyanfq` at `3ba6c472b` connects that read to the existing Drive client. Both earlier verification runs closed.

The standard Process run `package-process-cf12d832f0c6a01bf3d0169197beec1be6a62c4b83c2cb428f190029960fe388` detected the Drive archive, registered its exact revision and extracted five ZIP members. The completed Temporal Activity returned Drive references. Independent readback confirmed the exact revisions, sizes and SHA-256 values of its manifest and `conversations.json`. The latter matches the retained original native-member digest. The native parser verified 225 records and advanced to chunking. After the worker rollout, Workbench again rendered the exact quote from the previously approved passage. Resume claim extraction from this verified storage prerequisite and continue the other historical recoveries only from independently verified copies.
