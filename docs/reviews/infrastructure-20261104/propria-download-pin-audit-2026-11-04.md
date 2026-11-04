# Propria download pin audit

Checked 2026-11-04, approximately 05:44–05:50 UTC. Read-only review: no repository files, deployments, services, databases, or installed tools were changed.

## Result

**The reported DuckDB download failure is confirmed.** The devbox Dockerfile requests a release asset that no longer exists in the release selected by `latest`. Other rolling downloads make the same build vulnerable to unrelated upstream changes. The dedicated DuckDB ELT image is a separate lane and already has an exact Python package version.

**Existing repair reviewed:** commit [1f8e207b89dd3af78247dfcddf382ec3da4c4b53](https://github.com/Cursedpotential/propria/commit/1f8e207b89dd3af78247dfcddf382ec3da4c4b53) already changes the devbox CLI to the v2.0.0 tarball and runs `duckdb --version`. Its URL and named-member tar extraction are correct. Do not duplicate that patch. It still lacks a checksum check and leaves the Python DuckDB install floating. Whether this commit has reached main or been deployed was not independently checked here.

## Evidence and scope

- Checkout: `E:\AI_Workspace\Projects\Propria`, local HEAD `a0b2690fa9ee93e86b782b049a7e6dbf55ff2c6a`.
- Enumerated 48 tracked Dockerfile/Containerfile variants, excluding `.dockerignore` files. Searched first-party Dockerfiles and build/install-related shell, PowerShell, Python, YAML, and TOML sources for release, installer, clone, package-install, and mutable-tag patterns. Vendored and fork source trees were excluded from the focused findings.
- Read complete relevant devbox, agent-ui, gateway, sandbox and Superset Dockerfiles, relevant Graphiti and workflow sections, and the devbox mise configuration.
- This is a build-input audit, not a full transitive-dependency, live-image, or vulnerability audit. No image was built and no downloaded executable was run.
- Tracked working-tree diff was empty at the final check; the checkout contains unrelated untracked files which were left untouched.
- The GitHub connector did not resolve the local HEAD (422, no commit found). Findings therefore refer to the local checkout and recorded hashes, not a claimed published commit.

## 1. Confirmed DuckDB breakage

Path: `modules/Probata/probata/deploy/docker/devbox/Dockerfile`, lines 71–72.

The file downloads:

`https://github.com/duckdb/duckdb/releases/latest/download/duckdb_cli-linux-amd64.zip`

An HTTP HEAD following redirects returned **404**, resolving to:

`https://github.com/duckdb/duckdb/releases/download/v2.0.0/duckdb_cli-linux-amd64.zip`

The upstream release API identifies `v2.0.0`, published 2026-10-21, and instead lists `duckdb-cli-linux-amd64.tar.gz`. This changes both the underscore-based filename and archive format. Replacing only `latest` with `v2.0.0` does not fix the build: the filename and `unzip` command must change too.

Two concrete options, both asset-availability verified by HTTP 200:

1. **Smallest repair to the old zip installation:** pin `v1.5.6/duckdb_cli-linux-amd64.zip`. It retains the existing extraction method and the 1.x major version. Published SHA-256: `6e89deac1ebbc36eed0291caf8b567b030c7b86ac35998f71854e22b3c5d5e2f`.
2. **Deliberate 2.0 migration:** pin `v2.0.0/duckdb-cli-linux-amd64.tar.gz`, verify SHA-256, and extract with tar. Published SHA-256: `c6507206baf7793c6013dbd82368469a45f20dc0e17a6f92f204602f652ed2bc`. Check archive layout and target CPU/runtime compatibility before adopting it.

The existing peer patch takes option 2. At approximately 05:49 UTC, the 24,424,037-byte v2.0.0 tarball was fetched into memory only. Its independently computed SHA-256 matches the published digest, and its sole member is a regular file named `duckdb`, 77,526,584 bytes. Therefore the patch's `tar -xzf /tmp/duckdb.tgz -C /usr/local/bin duckdb` targets a real archive member. The executable was not written or run. This does not validate target-machine execution or the full image build.

Neither option was runtime-tested in the devbox. These are verified upstream artifact identities, not claims that the complete image or workload passes.

The Python installation at devbox line 178 also installs bare `duckdb`. Its comment says the CLI and Python track latest together, but independent downloads and Docker layer caching do not guarantee they match. Choose one devbox DuckDB version and use it for both CLI and Python, with locked package hashes and a build-time version equality check.

Do not consolidate unrelated lanes automatically:

- `deploy/duckdb-elt/Dockerfile:2`: `duckdb==2.0.0`.
- `deploy/docker/temporal-worker/Dockerfile:39`: `duckdb==1.5.6`.
- `deploy/docker/docstore-worker/Dockerfile:11`: `duckdb==1.5.4`.
- `modules/Consignatio/casebible/tools/comm_timeline_mvp/Dockerfile:4`: `duckdb==1.4.3`.

The first three paths above are relative to `modules/Probata/probata/`. Versions alone do not establish whether each lane is currently deployed.

Upstream sources: [DuckDB 2.0 release](https://github.com/duckdb/duckdb/releases/tag/v2.0.0), [DuckDB 1.5.6 release](https://github.com/duckdb/duckdb/releases/tag/v1.5.6), [2.0 release metadata](https://api.github.com/repos/duckdb/duckdb/releases/tags/v2.0.0), [1.5.6 release metadata](https://api.github.com/repos/duckdb/duckdb/releases/tags/v1.5.6).

## 2. Other high-priority mutable inputs

Unless noted, paths below are relative to `modules/Probata/probata/`.

| Path and lines | Finding | Consequence and recommended treatment |
|---|---|---|
| `deploy/docker/devbox/Dockerfile:76`; `deploy/docker/graphiti-mcp/Dockerfile:36–37` | Unversioned uv installer | Build tool changes independently of repository code. Use exact uv artifact plus checksum, or a verified digest-pinned official uv image. |
| `deploy/docker/devbox/Dockerfile:166` | yq `releases/latest/download` | Silent version changes. Pin release and SHA-256. |
| `deploy/docker/devbox/Dockerfile:219–224,233–237,243–247` | Dynamically selects Obsidian, Surrealist and Ghostty assets | A new release can change asset naming, ABI, dependencies, or selection cardinality. Store exact release URL, filename, checksum and target OS/architecture. |
| `deploy/docker/devbox/Dockerfile:88,103,110–112,122–123,141,191,251,272` | Floating mise, Bun, Go, Rust/rustup/tauri-cli, SurrealDB, Chrome, Ollama and Homebrew | Same source produces a different toolchain. Pin resolved tool and installer versions/commits; preserve an intentional update process. `cargo install --locked` pins dependencies for a selected crate but does not select an exact tauri-cli release by itself. |
| `deploy/docker/devbox/Dockerfile:102–105,157,178,255` | Unversioned npm globals, glances/Python extras and `playwright@latest` | Dependency and browser drift. Use exact versions with committed lock data. Match Playwright package and browser revisions. |
| `deploy/docker/devbox/mise-config.toml:8–14` | Seven tools use `latest` | First-use tools remain mutable even after fixing the image. Replace with intentionally selected exact versions or record resolved versions in a maintained lock. |
| `deploy/docker/agent-ui/Dockerfile:26–28` | Clones default branch, then `pnpm install --no-frozen-lockfile` | Both upstream source and resolved dependencies can change. Pin a proven upstream commit and enforce the appropriate frozen lockfile. No proven commit was established in this audit. |
| Root `deploy/superset/Dockerfile:1` | `FROM apache/superset:latest` | Base image can change on rebuild. Record a tested version and registry digest before adopting a pin. No live-image digest was inspected. |
| `deploy/docker/gateway/Dockerfile:23–24`; `deploy/docker/sandbox/Dockerfile:15` | Bare LiteLLM/OpenCode and FastAPI/Uvicorn installs | Direct dependency versions drift. Use explicit lock inputs. Gateway comments say LiteLLM is disabled, so this finding is not a claim about active model routing. |
| `modules/Probata/probata/.github/workflows/spacedrive-server.yml:230` | Embedded Dockerfile runs floating rustup | Pin installer/toolchain. This nested workflow file is not proof of an active root GitHub Actions workflow. |

Several devbox commands end with broad `|| true`, notably Ollama line 251 and the Chrome/Obsidian command chains. A download/install failure can therefore become a successful image build with missing software. Optional tools should report a deliberate omission; required tools should fail the build with clear diagnostics.

The Go comment explicitly says “never hardcode a version.” That describes existing file intent, not authorization to silently change the policy. If current tools are required, resolve versions in a deliberate update step, review the result, and build from that fixed manifest.

## 3. Verified artifact pin candidates

The following exact artifact names and digests were read from the publishers' GitHub release API. Both DuckDB URLs received an additional HTTP HEAD availability check; the v2.0.0 tarball's bytes, checksum, and member list were also independently verified in memory as described above. Other artifact hashes were not independently recomputed. Non-DuckDB entries are candidates for validation, not tested compatibility recommendations.

| Tool | Release | Artifact | Published SHA-256 |
|---|---|---|---|
| DuckDB, minimal zip repair | `v1.5.6` | `duckdb_cli-linux-amd64.zip` | `6e89deac1ebbc36eed0291caf8b567b030c7b86ac35998f71854e22b3c5d5e2f` |
| DuckDB, deliberate major migration | `v2.0.0` | `duckdb-cli-linux-amd64.tar.gz` | `c6507206baf7793c6013dbd82368469a45f20dc0e17a6f92f204602f652ed2bc` |
| uv, version already used by dedicated ELT base | `0.9.7` | `uv-x86_64-unknown-linux-gnu.tar.gz` | `b26fcc8dfa1c39b5a5613445af3be3eefda45d9a39359bee271eafe34913583e` |
| yq | `v4.54.1` | `yq_linux_amd64` | `8e34fc298390875de416e6a4afcb8cabeceb25d9aa8506c1a2f9353cf702ea5f` |
| Surrealist | `surrealist-v3.9.13` | `Surrealist_3.9.13_amd64.deb` | `13bf43470d4b798698a571c78406f64e1c1ba71b40cf07ead451d260e6532ae7` |
| Obsidian | `v1.15.0` | `obsidian_1.15.0_amd64.deb` | `251805fdcb696af32129e8f5e8656f6688802fc38b169822175d23a74c5174b3` |
| Ghostty Ubuntu | `1.3.1-0-ppa2` | `ghostty_1.3.1-0.ppa2_amd64_24.04.deb` | `478d440153ef544426418efc7d6d8901715359f452c46be29071901a94b8cd47` |

Release metadata: [uv 0.9.7](https://api.github.com/repos/astral-sh/uv/releases/tags/0.9.7), [yq v4.54.1](https://api.github.com/repos/mikefarah/yq/releases/tags/v4.54.1), [Surrealist 3.9.13](https://api.github.com/repos/surrealdb/surrealist/releases/tags/surrealist-v3.9.13), [Obsidian 1.15.0](https://api.github.com/repos/obsidianmd/obsidian-releases/releases/tags/v1.15.0), [Ghostty Ubuntu 1.3.1](https://api.github.com/repos/mkasberg/ghostty-ubuntu/releases/tags/1.3.1-0-ppa2).

Astral's [Docker guidance](https://docs.astral.sh/uv/guides/integration/docker/) supports exact version selection and recommends digest pins where reproducibility matters. Version tags without checked hashes still permit replacement of upstream bytes.

## 4. Separate source-provenance defect

Devbox lines 81 and 145 install public-index `memsearch==0.4.19` and `cocoindex-code==0.2.41`. Root `AGENTS.md` expressly prohibits public PyPI installs for both and routes these tools to the private patched forks under `E:\AI_Workspace\plugins\forks\`. The memsearch reference identifies `0.4.19+propria8`.

An exact public-package version is not a substitute for the required private fork. The deployment owner should select and verify the exact private-fork commits/artifacts and preserve those modifications. This audit did not inspect or choose new fork pins.

## 5. Good existing patterns to retain

- Devbox lines 281–285 pin ttyd 1.7.7 and check SHA-256 before execution. This is the nearest existing model for fixing release downloads.
- Graphiti upstream is pinned to commit `4f62cfe7a2d519e55bfdf2dc4a2fd06649dc00b3` and core version 0.29.3. Its `git clone` is not itself a floating-source finding; the floating uv installer is separate.
- Weaviate UI pins upstream commit `389a3f9d0fc452e232e741d55db9ee2c69f84b85`. Its clone is not a floating-source finding.
- Exact DuckDB package versions in the dedicated worker lanes should be evaluated independently rather than unified just because devbox download selection broke.

## Completion and validation boundary

Audit complete. Suggested sequence for the existing deployment owner: finish the existing DuckDB patch with the verified checksum and a paired Python version; resolve private-fork provenance; then lock remaining rolling installers and required-tool checks. Rebuild and validate through the existing approved infrastructure, without creating a new test container or changing live data solely for this audit.

Before declaring the full fix verified: check executable version, CLI/Python equality, representative read-only SQL/Parquet behavior, and the existing build/health workflow. Those runtime checks were not performed here. The v2.0.0 tarball hash and archive-member checks did pass.

Local source SHA-256 values:

- Devbox Dockerfile: `0a8f81ea571e806a4bd167bcf21503a5e532a8b1b9d370786dc7f80fa30a3eee`.
- Graphiti Dockerfile: `daf662b6101f8fb027dc18a7f4cff743eb3325b8a393456226f10672abfe7427`.
- Agent UI Dockerfile: `b3e458e50de8f4edccf29db252af63f8f7ebf861b40ae78fbd4b9bf0171920f9`.

## Publication provenance

Prepared 2026-11-04 from the completed read-only investigation. Original report SHA-256: `449598754a5f5048aca36dd332677ada1f1239d8658f57bc27255732915bb8e8`. This documentation copy preserves the dated findings; later live changes require new observations.
