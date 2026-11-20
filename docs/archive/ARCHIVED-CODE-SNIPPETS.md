# Archived code snippets

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Asked for by Matt on 2026-11-15 at 17:00: "a document or a file that's got old archived code snippets put it there."

This file holds code that has been removed from Propria, so it can be read or brought back without digging through Git.

**How it works**
- Before any code is removed, it is copied in here first, and only then deleted.
- One entry per removed workflow, Activity group, binary or file.
- Nothing here runs or compiles. To bring something back, copy it out into the module again.
- Git history keeps the full files too. Each entry names the last commit that still had the code.

**Where removals come from:** `docs/planning/intermediate-intelligence-20261113/REEVALUATION-20261115.md` §5d (Matt's 16:59 ruling) and `E1-ENGINE-DESIGN.md` §4. Removals happen during the E1 build.

## Index

| Entry | Was at | Group | Removed (date, commit) | Last commit with it |
|---|---|---|---|---|
| Container Studio approval Activities' HTTP call (`post`, `client`, `ActivitiesFromEnvironment`) | `modules/Probata/probata/modules/engine/studioproposal/activities.go` | replaced (no HTTP hop) | 2026-11-16, task steps | `e4582e72b` |
| `chunkers._json_repair_fallback`'s own json-repair call | `modules/Probata/probata/server/tools/repair/chunkers.py` | consolidated | 2026-11-16, task steps | `e4582e72b` |
| Container Studio CLI `candidates rescan` | `modules/Consignatio/ContainerStudio/src/propria_containerkit/cli.py` | replaced (rescan as a step and workflow) | 2026-11-20, task smsflow | `2713af506` |

## Entry format

Copy this block for each removal:

````markdown
### <registered name or file>

- **Was at:** `<path>:<lines>`
- **Group:** old ingest / retired / maintenance (removed)
- **What it did:** <one sentence>
- **Why removed:** <Matt's ruling, with date>
- **Removed in:** `<commit>` on <date>. **Last commit with it:** `<commit>`.
- **Depended on:** <Activities, tables, settings it used>

```go
// the removed code, unchanged
```
````

## Entries

### Container Studio approval Activities' HTTP call (`post`, `client`, `ActivitiesFromEnvironment`)

- **Was at:** `modules/Probata/probata/modules/engine/studioproposal/activities.go` (the constants, struct, constructor and the two functions below)
- **Group:** replaced. Not one of the 16:59 groups: the capability stays; only the transport changed.
- **What it did:** `execute_container_studio_proposal` and `remind_container_studio_proposal` POSTed to the Platform API's private `/v1/studio/proposals/{id}/decisions/{decision}/execute` and `/v1/studio/proposals/{id}/reminders` routes at `PLATFORM_API_URL` and classified the HTTP answer.
- **Why removed:** Matt, 2026-11-16 10:27-10:32 (S4 option B): no HTTP hop; "registered as an Activity and a workflow in Temporal and it all stays neat together". The Activities now run Container Studio's own `ProposalRunner` as child steps of the Go worker (`server/studio/steps.py`), with the same names, validation and error classes. The Platform API routes stay, so a worker still on the older build can finish.
- **Removed in:** task steps on 2026-11-16 (Claude Code · Opus 5.5). **Last commit with it:** `e4582e72b`.
- **Depended on:** `PLATFORM_API_URL`; imports `bytes`, `fmt`, `io`, `net`, `net/http`, `os`, `strings`, `time`.

```go
// PlatformURLEnv names the proffer worker's setting for the private Platform API, where Container Studio is mounted
// (deploy/proffer-worker.yaml; the same setting the package workflow's review-decision lookup reads).
const PlatformURLEnv = "PLATFORM_API_URL"

// finalStatuses are the Platform answers no retry can change: the decision is unknown, not Matt's, malformed or
// already decided.
var finalStatuses = map[int]bool{400: true, 403: true, 404: true, 409: true, 422: true}

// Activities carries out Container Studio approvals for the workflow by calling the Platform API.
//
// PlatformURL is the Platform API base (PLATFORM_API_URL); HTTP is the client (nil means one with a 20-second dial
// timeout and no overall timeout, so a long create/adopt is bounded only by the Activity's StartToCloseTimeout and
// heartbeat). A nil *Activities is valid: every call fails non-retryably naming PLATFORM_API_URL.
type Activities struct {
	PlatformURL string
	HTTP        *http.Client
}

// ActivitiesFromEnvironment builds the Activities from PLATFORM_API_URL.
// Inputs: the process environment. Outputs: the Activities (an empty URL is kept and refused at call time, so the
// worker still starts and the failure names the setting). Effects: none.
func ActivitiesFromEnvironment() *Activities {
	return &Activities{PlatformURL: strings.TrimSpace(os.Getenv(PlatformURLEnv))}
}

// post sends one empty-JSON POST to a private Platform route while heartbeating and classifies the answer.
// Output: the route's JSON object (an unreadable 200 body is an empty map). Exactly 200 succeeds; 400/403/404/409/422
// are final ProposalActivityFailed errors carrying the route's error.message; other statuses are retryable
// ProposalActivityFailed; transport failures are retryable ProposalConnection (the retry replays the stored decision).
func (a *Activities) post(ctx context.Context, path string, heartbeat map[string]string) (map[string]any, error) {
	if a == nil || strings.TrimSpace(a.PlatformURL) == "" {
		return nil, temporal.NewNonRetryableApplicationError("set "+PlatformURLEnv+" on the proffer worker to the existing private Platform API", ErrorConfiguration, nil)
	}
	stop := make(chan struct{})
	defer close(stop)
	if activity.IsActivity(ctx) {
		activity.RecordHeartbeat(ctx, heartbeat)
		go func() {
			ticker := time.NewTicker(heartbeatEvery)
			defer ticker.Stop()
			for {
				select {
				case <-stop:
					return
				case <-ctx.Done():
					return
				case <-ticker.C:
					activity.RecordHeartbeat(ctx, heartbeat)
				}
			}
		}()
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodPost, strings.TrimRight(strings.TrimSpace(a.PlatformURL), "/")+path, bytes.NewReader([]byte("{}")))
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError("the "+PlatformURLEnv+" value is not a valid URL", ErrorConfiguration, nil)
	}
	request.Header.Set("Content-Type", "application/json")
	response, err := a.client().Do(request)
	if err != nil {
		return nil, temporal.NewApplicationError("Platform connection failed; the retry replays the stored decision", ErrorConnection)
	}
	defer response.Body.Close()
	data := map[string]any{}
	if body, readErr := io.ReadAll(response.Body); readErr == nil {
		if json.Unmarshal(body, &data) != nil || data == nil {
			data = map[string]any{}
		}
	} else if response.StatusCode == http.StatusOK {
		return nil, temporal.NewApplicationError("Platform connection failed while reading the answer; the retry replays the stored decision", ErrorConnection)
	}
	if response.StatusCode != http.StatusOK {
		message := fmt.Sprintf("Platform returned HTTP %d", response.StatusCode)
		if detail, ok := data["error"].(map[string]any); ok {
			if text, ok := detail["message"].(string); ok && text != "" {
				message = text
			}
		}
		if finalStatuses[response.StatusCode] {
			return nil, temporal.NewNonRetryableApplicationError(message, ErrorFailed, nil)
		}
		return nil, temporal.NewApplicationError(message, ErrorFailed)
	}
	return data, nil
}

// client returns the configured HTTP client or one with a 20-second dial timeout and no overall timeout.
func (a *Activities) client() *http.Client {
	if a.HTTP != nil {
		return a.HTTP
	}
	return &http.Client{Transport: &http.Transport{
		Proxy:                 http.ProxyFromEnvironment,
		DialContext:           (&net.Dialer{Timeout: 20 * time.Second}).DialContext,
		TLSHandshakeTimeout:   20 * time.Second,
		ResponseHeaderTimeout: 0,
	}}
}
```

### `chunkers._json_repair_fallback`'s own json-repair call

- **Was at:** `modules/Probata/probata/server/tools/repair/chunkers.py:381-398` (the import and the `json_repair.loads` call inside `_json_repair_fallback`; the rest of the function stays)
- **Group:** consolidated (owner 2026-11-16 10:44, "we don't need to have overlapping functionality"; `REPAIR-TOOLS-INVENTORY.md`, the JSON row).
- **What it did:** imported json-repair and ran `json_repair.loads` on the whole document when the streaming ijson reader could not go on.
- **Why removed:** the same capability as the `repair.json-repair` tool. Both now call `json_repair_text.repair_json_text`. A valid document still comes back as parsed; a document with no JSON structure is now a failed chunk with a `json_repair_failed` event instead of an empty node.
- **Removed in:** task steps on 2026-11-16 (Claude Code · Opus 5.5). **Last commit with it:** `e4582e72b`.
- **Depended on:** json-repair 0.62.0 (`requirements.txt`).

```python
    try:
        import json_repair
    except ImportError:
        rep.events.append(
            RepairEvent(kind="json_repair_unavailable", detail="json-repair not installed", severity=LOSSY)
        )
        failed = Chunk(index=start_index, kind="object", node=None, ok=False, error="json-repair not installed")
        rep.record(failed)
        yield failed
        return

    with open_text(path) as fh:
        raw = fh.read()

    # skip_json_loads is deliberately NOT set: this path is also reached when the
    # document is valid but simply has no array to stream, and the repair parser
    # can mutate already-valid JSON.
    data = json_repair.loads(raw)
```

### Container Studio CLI `candidates rescan`

- **Was at:** `modules/Consignatio/ContainerStudio/src/propria_containerkit/cli.py:118-121` (the subcommand and its flags) and `:187-198` (its branch); `check-sources` stays.
- **Group:** replaced (rescan as a step and workflow).
- **What it did:** ran `locations.rescan_candidates` from a shell, dry run unless `--apply`, with the Unity lookup unless `--no-unity`.
- **Why removed:** it was hand-run against the live store on 2026-11-17 and rewrote 5 of 92 candidate containers before being stopped (`modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-17-container-studio-into-the-go-agent.md`, "Rescan as a step"). Matt: "If something does not process correctly, you do not manually process it. You fix the process and fucking run it again." The rescan now runs as `container_studio_candidates_rescan_step` under `ContainerStudioCandidatesRescanWorkflow` on the proffer worker, started by `POST /api/studio/api/candidates/rescan`. The library function `rescan_candidates` stays.
- **Removed in:** task smsflow on 2026-11-20 (Claude Code · Opus 5.5). **Last commit with it:** `2713af506`.
- **Depended on:** `CS_DB_*`, `CS_SCAN_ROOTS_JSON` and the other location settings, `WORKBENCH_API_BASE` (Unity lookup).

```python
    res=candsub.add_parser('rescan',help='Re-run the detectors on saved candidates over their current locations; unresolved sources are flagged, never block (exit 0)')
    res.add_argument('--container',action='append',default=[],help='Candidate container ID; repeatable (default: all)')
    res.add_argument('--apply',action='store_true',help='Replace the candidate rows (default: dry run, writes nothing)')
    res.add_argument('--no-unity',action='store_true',help='Skip the Unity hash-and-size lookup for sources not found under the roots')
# ...
                else:
                    # A source not found is a flag on its candidate, never a blocked container or a failed run (Matt
                    # 2026-11-16 11:18). Claude Code · Opus 5.5 · 2026-11-16 (task studio).
                    finder=None if args.no_unity else unity_copies_finder()
                    result=rescan_candidates(ws,locations,container_ids=args.container or None,apply=args.apply,
                                             finder=finder,progress=progress)
                    _dump(result)
                    totals=result['totals']
                    if totals['unresolved_sources']:
                        print(f"container-studio: {totals['unresolved_sources']} source(s) in "
                              f"{totals['with_unresolved_sources']} container(s) not found; flagged on their candidates "
                              f"(source_state=unresolved){'' if args.apply else ' in this dry run'}",file=sys.stderr)
```
