# Workbench chat prompts

Each prompt lives in `<name>/v<N>.json` and declares its identifier as
`<name>@v<N>`. The file contains the system prompt, user prompt, variable
defaults, compatible pass kind and notes about the version. Take a new version
by copying the last JSON file, updating its reference and recording the change
in its notes. Keep prior versions for saved Workbench configurations.

Select a version in Workbench by setting the pass's `prompt_ref`. A selected
version uses its own system and user templates. Pass `variables` can override
its declared static defaults by name.

For a task-wide deployment default, set `CHAT_PROMPT_<TASK>` to the versioned
reference. Use uppercase and replace hyphens with underscores. When a task
is shared by different pass kinds, use `CHAT_PROMPT_<KIND>_<TASK>` for a
specific kind. A kind-specific setting takes precedence over a compatible
task-wide setting. Explicit Workbench selections take precedence over either
environment setting. With no compatible environment setting, the bundled
mode uses the references in `../chat_pass_defaults.json`; saved legacy modes
can continue to supply inline prompts.

Templates use `{{name}}`. Declare static defaults in `variables`, and list
generated values in `runtime_variables`. Runtime values are inserted once,
after the API has pinned the template and variable bindings for the run.
These names are supported:

- Pass metadata: `pass_id`, `pass_kind`, `task`, `window_index`,
  `window_count`, `window_resolution`, `output_schema`.
- Source and derived context: `target_text`, `preceding_context`,
  `following_context`, `original_speaker`, `statement_timestamp`,
  `conversation_branch`, `existing_observations`, `uncovered_source_spans`,
  `detected_entities`, `detected_time_expressions`, `detected_quantities`.
  These variables belong in the user prompt.

Keep case data and credentials out of prompt files and configured static
variables. Running workflows use their own pinned system and user templates,
variable bindings, version and digest. The worker draws runtime context from
the approved source when the pass runs.

## Deployment and comparison

In the API's shared chat environment file (CHAT_INFERENCE_ENV_FILE), choose a task default such as `CHAT_PROMPT_EXTRACTION=source-details@v2`. To select by pass kind and task, set `CHAT_PROMPT_EXTRACTION_OMISSION=source-additional@v3`. The latter applies to an extraction pass using the task named omission. A Workbench selection overrides the environment. Environment changes take effect when the API next reads its new process environment. A saved Workbench selection applies at the next submission. Neither changes an in-flight workflow.

Keep any active baseline untouched. For a comparison use a separate mode and choose **Run fresh for comparison** on the exact passage. Paste the completed baseline ID. The API checks the original version, scope, chunk and spans against Temporal, then freezes only the earlier model references and controlled codes into the new request. A baseline from another window is refused. To continue an earlier fresh recipe on another selection in the same approved conversation through the API, supply `replay_settings_from` instead of a mode and baseline ID. Original task selections must still be enabled. Older snapshots retain the previous parser and source layout.

The resolution is the target unit. Target size and overlap count those units (characters for character windows). Before and after are characters of the same original piece. Neighbor count and character budget bound the surrounding exchanges already available from the reader. Selection uses the existing bounded source batches. The window limit and pass timeout protect against runaway calls. The receipt records any hit limit. The conditions are alternatives. No conditions selects every target. Uncovered describes a gap in prior model spans, not an inference about why the wording was omitted. Composite also checks for a reading extending outside a narrow target. A disagreement can be targeted using prior checks. Keep prior readings disabled for blind passes. Enable them for directed recovery.

The initial pass reads tone before details. Separate timing from sentiment. For time resolution, use the original statement clock and an explicit expression, never the processing date. For a short supplementary pass, try the clause template after the broader detail pass. A narrower target may split a qualifier. Compare results with the original instead of ranking modes by output volume. The optional repair uses the shared JSON parser after strict parsing fails. A repaired structure must still pass exact-source validation. Repair counters do not certify meaning.

Use `python -m server.tools.chat_extraction_compare --help` for private reports. Supply the approved manifest, Workbench URL and an output outside Git. Add a second checkpoint or a JSON mapping of window numbers to additional run IDs using `--additional`. Rerun against the same output to retain verified baseline rows. Treat overlaps and different forms as proposals for review. A missing receipt is not a confirmed miss.

The OpenRouter Chat connection reads only the dedicated secret mount configured by OPENROUTER_CHAT_SECRET_PATH. Its credential does not select models for Decisions. Restrict allowed models and cost in the provider account. Select a compatible model for each task in Workbench. No model is chosen automatically when a provider fails.
