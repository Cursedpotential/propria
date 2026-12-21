import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import type { ClaimCitation } from "@/lib/chat-claim-review";
import {
  chatModelProviders,
  chatModelSettingsApi,
  chatModelSettingsKey,
  chatPassConditions,
  chatPassWindowDefaults,
  chatWindowResolutions,
  type ChatModelChoice,
  type ChatModelProvider,
  type ChatModelSettings,
  type ChatPass,
  type ChatPassKind,
  type ChatPassMode,
  type ChatPassWindow,
  type ChatPromptCatalog,
  type ChatWindowResolution,
} from "@/lib/chat-model-settings";

const tasks = [
  ["extraction", "Extraction"],
  ["omission", "Optional source detail"],
  ["classification", "Classification"],
  ["attribution", "Attribution"],
] as const;
const selectClass = "min-w-0 rounded-pw-control border border-pw-border-subtle bg-pw-surface px-2 py-1";

const passLabels = {
  sentiment: "Sentiment",
  extraction: "Extraction",
  classification: "Classification",
  attribution: "Attribution",
} satisfies Record<ChatPassKind, string>;
const passOrder = { sentiment: 0, extraction: 1, classification: 2, attribution: 2 };
const tuningFields = [
  { key: "temperature", label: "Temperature", min: 0, max: 2, step: "any" },
  { key: "max_tokens", label: "Maximum output tokens", min: 1, max: 32768, step: 1 },
  { key: "top_p", label: "Top P", min: 0, max: 1, step: "any" },
] as const;
const tuningKeys = new Set<string>(tuningFields.map(({ key }) => key));

function taskLabel(task: string) {
  return tasks.find(([id]) => id === task)?.[1] ?? task;
}

function newId(prefix: string) {
  return `${prefix}-${crypto.randomUUID()}`;
}

function newPass(kind: ChatPassKind, mode: ChatPassMode, modes: ChatPassMode[]): ChatPass {
  const template =
    mode.passes.find((pass) => pass.kind === kind) ??
    modes.flatMap((item) => item.passes).find((pass) => pass.kind === kind);
  if (template) return { ...template, id: newId("pass"), enabled: false };
  return {
    id: newId("pass"),
    kind,
    task: kind,
    enabled: false,
    system: "",
    prompt: "",
    variables: {},
    parameters: {},
    timeout_seconds: 90,
  };
}

function validateSettings(settings: ChatModelSettings) {
  for (const mode of settings.modes) {
    if (!mode.name.trim()) return "Name every mode.";
    if (!mode.passes.some((pass) => pass.enabled && pass.kind === "extraction")) {
      return `Enable an extraction pass in ${mode.name}.`;
    }
    for (const { window } of mode.passes) {
      if (window && (window.overlap ?? 0) >= (window.target_size ?? 1)) {
        return `Set overlap below the target size in ${mode.name}.`;
      }
    }
    for (const pass of mode.passes.filter((item) => item.enabled)) {
      const choice = settings.tasks[pass.task];
      if (!choice?.model) return `Configure the ${taskLabel(pass.task)} task for ${mode.name}.`;
      if (
        choice.provider === "openrouter_decisions" &&
        (!["classification", "attribution"].includes(pass.kind) || Object.keys(pass.parameters).length)
      ) {
        return "OpenRouter Decisions requires a classification or attribution pass with empty parameters.";
      }
    }
  }
  return "";
}

function PassEditor({
  pass,
  index,
  taskIds,
  mode,
  catalog,
  onChange,
}: {
  pass: ChatPass;
  index: number;
  taskIds: string[];
  mode: ChatPassMode;
  catalog: ReturnType<typeof usePromptCatalog>;
  onChange: (mode: ChatPassMode) => void;
}) {
  function change(patch: Partial<ChatPass>) {
    onChange({ ...mode, passes: mode.passes.map((item) => (item.id === pass.id ? { ...item, ...patch } : item)) });
  }

  function canMove(offset: number) {
    const adjacent = mode.passes[index + offset];
    return adjacent && passOrder[adjacent.kind] === passOrder[pass.kind];
  }

  function move(offset: number) {
    const passes = [...mode.passes];
    passes.splice(index, 1);
    passes.splice(index + offset, 0, pass);
    onChange({ ...mode, passes });
  }

  return (
    <fieldset className="min-w-0 space-y-2 rounded-pw-control border border-pw-border-subtle p-3">
      <legend className="px-1 font-medium">
        {passLabels[pass.kind]} · {taskLabel(pass.task)}
      </legend>
      <div className="flex flex-wrap gap-2">
        <label className="flex items-center gap-1">
          <input
            type="checkbox"
            checked={pass.enabled}
            onChange={(event) => change({ enabled: event.target.checked })}
          />
          Enabled
        </label>
        <button type="button" className="pw-button" disabled={!canMove(-1)} onClick={() => move(-1)}>
          Move up
        </button>
        <button type="button" className="pw-button" disabled={!canMove(1)} onClick={() => move(1)}>
          Move down
        </button>
        <button
          type="button"
          className="pw-button"
          onClick={() => {
            const passes = [...mode.passes];
            passes.splice(index + 1, 0, { ...pass, id: newId("pass") });
            onChange({ ...mode, passes });
          }}
        >
          Duplicate pass
        </button>
        <button
          type="button"
          className="pw-button"
          onClick={() => {
            onChange({ ...mode, passes: mode.passes.filter((item) => item.id !== pass.id) });
          }}
        >
          Remove pass
        </button>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="grid gap-1">
          Model task
          <select className={selectClass} value={pass.task} onChange={(event) => change({ task: event.target.value })}>
            {!taskIds.includes(pass.task) && <option value={pass.task}>{taskLabel(pass.task)}</option>}
            {taskIds.map((task) => (
              <option key={task} value={task}>
                {taskLabel(task)}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1">
          Timeout (seconds)
          <input
            className={selectClass}
            type="number"
            min={1}
            max={180}
            step={1}
            required
            value={pass.timeout_seconds || ""}
            onChange={(event) => change({ timeout_seconds: Number(event.target.value) })}
          />
        </label>
      </div>
      <PassPromptEditor pass={pass} catalog={catalog} onChange={change} />
      <details className="space-y-2">
        <summary className="cursor-pointer">Source windows and run conditions</summary>
        <PassWindowEditor pass={pass} onChange={change} />
      </details>
      <details className="space-y-2">
        <summary className="cursor-pointer">Model tuning</summary>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={pass.repair_json ?? true}
            onChange={(event) => change({ repair_json: event.target.checked })}
          />
          Retry malformed JSON once
        </label>
        <ModelTuning value={pass.parameters} onChange={(parameters) => change({ parameters })} />
      </details>
    </fieldset>
  );
}

function usePromptCatalog() {
  return useQuery({
    queryKey: [...chatModelSettingsKey, "prompts"],
    queryFn: ({ signal }) => chatModelSettingsApi.prompts(signal),
    retry: false,
  });
}

function inheritedPromptRef(pass: ChatPass, catalog?: ChatPromptCatalog) {
  if (!catalog) return undefined;
  const task = pass.task.replaceAll("-", "_");
  const ref = catalog.task_defaults[`${pass.kind}_${task}`] ?? catalog.task_defaults[task];
  return catalog.prompts.find((prompt) => prompt.ref === ref && prompt.kind === pass.kind)?.ref;
}

function PassPromptEditor({
  pass,
  catalog,
  onChange,
}: {
  pass: ChatPass;
  catalog: ReturnType<typeof usePromptCatalog>;
  onChange: (patch: Partial<ChatPass>) => void;
}) {
  const options = catalog.data?.prompts.filter((item) => item.kind === pass.kind) ?? [];
  const inherited = inheritedPromptRef(pass, catalog.data);
  const ref = pass.prompt_ref || inherited;
  const template = options.find((item) => item.ref === ref);
  const system = template?.system ?? pass.system;
  const prompt = template?.prompt ?? pass.prompt;
  const variables = template
    ? Object.fromEntries(Object.entries(template.variables).map(([key, value]) => [key, pass.variables[key] ?? value]))
    : pass.variables;

  function preview(text: string) {
    return text.replace(/\{\{([A-Za-z_][A-Za-z0-9_]{0,63})\}\}/g, (token, key: string) =>
      Object.hasOwn(variables, key) ? variables[key] : token
    );
  }

  return (
    <details className="space-y-2">
      <summary className="cursor-pointer">Prompt · {template?.name ?? ref ?? "Inline"}</summary>
      <label className="grid gap-1">
        Prompt template
        <select
          className={selectClass}
          value={pass.prompt_ref ?? ""}
          disabled={!catalog.isSuccess}
          onChange={(event) => onChange({ prompt_ref: event.target.value || null })}
        >
          <option value="">{inherited ? `Task default (${inherited})` : "Inline prompt"}</option>
          {pass.prompt_ref && !template && <option value={pass.prompt_ref}>{pass.prompt_ref}</option>}
          {options.map((item) => (
            <option key={item.ref} value={item.ref}>
              {item.name} ({item.ref})
            </option>
          ))}
        </select>
      </label>
      {catalog.isPending && <p role="status">Loading prompt library…</p>}
      {catalog.isError && <p role="status">Prompt library unavailable. Retry with Refresh saved settings.</p>}
      {ref && !template && catalog.isSuccess && <p role="alert">This prompt revision is unavailable.</p>}
      {!!template?.notes && <p className="text-pw-text-muted">{template.notes}</p>}
      {!ref && (
        <>
          <label className="grid gap-1">
            System prompt
            <textarea
              className={selectClass}
              rows={4}
              maxLength={16000}
              value={pass.system}
              onChange={(event) => onChange({ system: event.target.value })}
            />
          </label>
          <label className="grid gap-1">
            Prompt
            <textarea
              className={selectClass}
              rows={5}
              maxLength={16000}
              value={pass.prompt}
              onChange={(event) => onChange({ prompt: event.target.value })}
            />
          </label>
        </>
      )}
      <ObjectEditor
        label={template ? "Template variable overrides (JSON object)" : "Variables (JSON object of text values)"}
        value={pass.variables}
        textOnly
        onChange={(overrides) => onChange({ variables: overrides as Record<string, string> })}
      />
      {template && Object.keys(template.variables).length > 0 && (
        <p className="text-pw-text-muted">Available variables include {Object.keys(template.variables).join(", ")}.</p>
      )}
      {(!ref || template) && (
        <details className="space-y-2">
          <summary className="cursor-pointer">Prompt preview</summary>
          <p className="text-pw-text-muted">Source and runtime values are inserted during the run.</p>
          {!!template?.runtime_variables.length && (
            <p className="text-pw-text-muted">Runtime inputs include {template.runtime_variables.join(", ")}.</p>
          )}
          <div>
            <div className="font-medium">System</div>
            <pre className="max-h-52 overflow-auto whitespace-pre-wrap break-words">{preview(system)}</pre>
          </div>
          <div>
            <div className="font-medium">Prompt</div>
            <pre className="max-h-52 overflow-auto whitespace-pre-wrap break-words">{preview(prompt)}</pre>
          </div>
        </details>
      )}
    </details>
  );
}

function PassWindowEditor({
  pass,
  onChange,
}: {
  pass: ChatPass;
  onChange: (patch: Partial<ChatPass>) => void;
}) {
  const window = { ...chatPassWindowDefaults, ...pass.window };
  const conditions = pass.when ?? [];
  const numericFields = [
    ["target_size", window.resolution === "characters" ? "Characters per window" : "Units per window", 1, 12000],
    ["overlap", "Overlap (units)", 0, Math.max(0, window.target_size - 1)],
    ["before", "Context before (characters)", 0, 8000],
    ["after", "Context after (characters)", 0, 8000],
    ["neighbors", "Neighboring turns", 0, 8],
    ["context_chars", "Neighbor text limit (characters)", 0, 8000],
    ["max_batches", "Maximum windows", 1, 64],
  ] as const satisfies ReadonlyArray<readonly [Exclude<keyof ChatPassWindow, "resolution">, string, number, number]>;

  return (
    <>
      <label className="grid gap-1">
        Resolution
        <select
          className={selectClass}
          value={window.resolution}
          onChange={(event) =>
            onChange({ window: { ...window, resolution: event.target.value as ChatWindowResolution } })
          }
        >
          {Object.entries(chatWindowResolutions).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <div className="grid gap-2 sm:grid-cols-2">
        {numericFields.map(([key, label, min, max]) => (
          <label className="grid gap-1" key={key}>
            {label}
            <input
              className={selectClass}
              type="number"
              min={min}
              max={max}
              step={1}
              required
              value={Number.isFinite(window[key]) ? window[key] : ""}
              onInvalid={(event) => event.currentTarget.closest("details")?.setAttribute("open", "")}
              onChange={(event) => onChange({ window: { ...window, [key]: event.target.valueAsNumber } })}
            />
          </label>
        ))}
      </div>
      <fieldset className="space-y-2">
        <legend className="font-medium">Run when any selected condition matches</legend>
        <p className="text-pw-text-muted">With no conditions selected, this pass runs for every eligible window.</p>
        <div className="flex flex-wrap gap-x-4 gap-y-2">
          {Object.entries(chatPassConditions).map(([key, label]) => {
            const condition = key as keyof typeof chatPassConditions;
            const checked = conditions.includes(condition);
            return (
              <label key={key} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    onChange({
                      when: checked ? conditions.filter((value) => value !== condition) : [...conditions, condition],
                    })
                  }
                />
                {label}
              </label>
            );
          })}
        </div>
      </fieldset>
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={pass.include_prior ?? false}
          onChange={(event) => onChange({ include_prior: event.target.checked })}
        />
        Include earlier pass results
      </label>
    </>
  );
}

function ObjectEditor({
  label,
  value,
  textOnly = false,
  reservedKeys,
  onChange,
}: {
  label: string;
  value: Record<string, unknown>;
  textOnly?: boolean;
  reservedKeys?: ReadonlySet<string>;
  onChange: (value: Record<string, unknown>) => void;
}) {
  return (
    <label className="grid gap-1">
      {label}
      <textarea
        className={selectClass}
        defaultValue={JSON.stringify(value, null, 2)}
        rows={3}
        spellCheck={false}
        onInvalid={(event) => event.currentTarget.closest("details")?.setAttribute("open", "")}
        onChange={(event) => {
          const input = event.currentTarget;
          try {
            const parsed: unknown = JSON.parse(input.value);
            if (
              !parsed ||
              typeof parsed !== "object" ||
              Array.isArray(parsed) ||
              (textOnly && Object.values(parsed).some((item) => typeof item !== "string"))
            ) {
              throw new Error("Invalid object");
            }
            const object = parsed as Record<string, unknown>;
            const reserved = Object.keys(object).find((key) => reservedKeys?.has(key));
            input.setCustomValidity(reserved ? `Set ${reserved} using its field above.` : "");
            if (!reserved) onChange(object);
          } catch {
            input.setCustomValidity(textOnly ? "Enter a JSON object with text values." : "Enter a JSON object.");
          }
        }}
      />
    </label>
  );
}

function ModelTuning({
  value,
  onChange,
}: {
  value: Record<string, unknown>;
  onChange: (parameters: Record<string, unknown>) => void;
}) {
  const extra = Object.fromEntries(Object.entries(value).filter(([key]) => !tuningKeys.has(key)));
  return (
    <>
      <div className="grid gap-2 sm:grid-cols-3">
        {tuningFields.map(({ key, label, min, max, step }) => {
          const setting = value[key];
          return (
            <label className="grid gap-1" key={key}>
              {label}
              <input
                className={selectClass}
                type="number"
                min={min}
                max={max}
                step={step}
                placeholder="Provider default"
                value={typeof setting === "number" ? setting : ""}
                onInvalid={(event) => event.currentTarget.closest("details")?.setAttribute("open", "")}
                onChange={(event) => {
                  const next = { ...value };
                  const number = event.target.valueAsNumber;
                  if (Number.isFinite(number)) next[key] = number;
                  else delete next[key];
                  onChange(next);
                }}
              />
            </label>
          );
        })}
      </div>
      <ObjectEditor
        label="Additional model parameters (JSON object)"
        value={extra}
        reservedKeys={tuningKeys}
        onChange={(parameters) => {
          const common = Object.fromEntries(Object.entries(value).filter(([key]) => tuningKeys.has(key)));
          onChange({ ...common, ...parameters });
        }}
      />
    </>
  );
}

const runtimeTasks = [
  ["shared-decision", "Shared decision default", "decision"],
  ["search-plan", "Interpret the question", "chat"],
  ["search-synthesis", "Review messages in context", "chat"],
  ["search-decision", "Search classification", "decision"],
  ["search-span", "Verify quoted passages", "decision"],
  ["search-verify", "Second opinion", "decision"],
  ["sms-segmentation", "SMS segmentation", "chat"],
  ["sms-decision", "SMS classification", "decision"],
] as const;

function runtimeKind(task: string) {
  return runtimeTasks.find(([key]) => key === task)?.[2];
}

function ProviderOptions({ task = "" }: { task?: string }) {
  const kind = runtimeKind(task);
  return (
    <>
      <option value="">{kind ? "Use default" : "Select provider"}</option>
      {Object.entries(chatModelProviders).filter(([key]) =>
          !kind || (kind === "decision" ? key === "openrouter_decisions" || key === "litellm" : key !== "openrouter_decisions")
        ).map(([key, label]) => (
        <option key={key} value={key}>
          {label}
        </option>
      ))}
    </>
  );
}

function ModelChoice({
  task,
  label,
  choice,
  citation,
  disabled,
  onChange,
}: {
  task: string;
  label: string;
  choice?: ChatModelChoice;
  citation?: ClaimCitation;
  disabled: boolean;
  onChange: (task: string, choice: ChatModelChoice | undefined) => void;
}) {
  const provider = choice?.provider;
  const catalog = useQuery({
    queryKey: [...chatModelSettingsKey, "catalog", provider],
    queryFn: ({ signal }) => chatModelSettingsApi.catalog(provider!, signal),
    enabled: !!provider,
  });
  const model = choice?.model ?? "";
  const models = catalog.data?.models ?? [];
  const test = useMutation({
    mutationFn: async ({ choice, scope }: { choice: ChatModelChoice; scope: "connection" | "selection" }) =>
      chatModelSettingsApi.test(choice, scope === "selection" ? citation : undefined),
  });
  const canTest = !!provider;
  const price = catalog.data?.prices?.[model];
  const free = new Set(catalog.data?.free_models ?? []);
  const [freeOnly, setFreeOnly] = useState(false);
  const locked = disabled || test.isPending;
  const currentResult = test.variables?.choice.provider === provider && test.variables?.choice.model === model;

  function change(next: ChatModelChoice | undefined) {
    test.reset();
    onChange(task, next);
  }

  return (
    <fieldset disabled={locked} className="min-w-0 space-y-2 rounded-pw-control border border-pw-border-subtle p-3">
      <legend className="px-1 font-medium">{label}</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="grid gap-1">
          Provider
          <select
            className={selectClass}
            value={provider ?? ""}
            onChange={(event) => {
              const next = event.target.value as ChatModelProvider | "";
              change(next ? { provider: next, model: "" } : undefined);
            }}
          >
            <ProviderOptions task={task} />
          </select>
          {catalog.data?.potentially_paid && !free.has(model) && (
            <span className="text-pw-text-muted">Model usage may incur charges.</span>
          )}
        </label>
        <label className="grid min-w-0 gap-1">
          Model
          <select
            className={selectClass}
            value={model}
            disabled={!provider || catalog.isLoading}
            onChange={(event) => {
              if (provider) change({ provider, model: event.target.value });
            }}
          >
            <option value="">{catalog.isLoading ? "Loading catalog…" : "Select model"}</option>
            {model && !models.includes(model) && <option value={model}>{model} (saved)</option>}
            {models.filter((name) => !freeOnly || !provider?.startsWith("openrouter_") || free.has(name) || name === model).map((name) => (
              <option key={name} value={name}>
                {name}{free.has(name) ? " · Free" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>
      {provider && (
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <button type="button" className="pw-button" disabled={catalog.isFetching}
            onClick={() => void catalog.refetch()}>Refresh models</button>
          {provider.startsWith("openrouter_") && (
            <label className="flex items-center gap-1">
              <input type="checkbox" checked={freeOnly} onChange={(e) => setFreeOnly(e.target.checked)} />
              Show free options
            </label>
          )}
          {model && (free.has(model) ? <span>Free</span> : price?.prompt && price?.completion ? (
            <span>USD per million tokens · {(Number(price.prompt) * 1e6).toFixed(4)} input · {(Number(price.completion) * 1e6).toFixed(4)} output</span>
          ) : <span>Price unavailable</span>)}
        </div>
      )}
      {catalog.isSuccess && model && !models.includes(model) && (
        <p role="alert">Saved model is no longer listed. Choose a replacement.</p>
      )}
      {catalog.error && <p role="alert">{catalog.error.message}</p>}
      {catalog.isSuccess && models.length === 0 && <p role="status">No models are available from this provider.</p>}
      {canTest && (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="pw-button"
            disabled={!model}
            onClick={() => {
              if (choice) test.mutate({ choice, scope: "connection" });
            }}
          >
            Check catalog
          </button>
          {citation && provider !== "openrouter_decisions" && (
            <button
              type="button"
              className="pw-button"
              disabled={!model}
              onClick={() => {
                if (choice) test.mutate({ choice, scope: "selection" });
              }}
            >
              Test model on selected passage
            </button>
          )}
        </div>
      )}
      {test.isPending && <p role="status">Testing {test.variables?.choice.model}…</p>}
      {currentResult && test.error && <p role="alert">{test.error.message}</p>}
      {currentResult && test.data && <p role={test.data.ok ? "status" : "alert"}>{test.data.detail}</p>}
    </fieldset>
  );
}

function SettingsForm({ initial, citation }: { initial: ChatModelSettings; citation?: ClaimCitation }) {
  const client = useQueryClient();
  const promptCatalog = usePromptCatalog();
  const [draft, setDraft] = useState(initial);
  const [selectedMode, setSelectedMode] = useState(initial.active_mode);
  const [newTask, setNewTask] = useState("");
  const [newProvider, setNewProvider] = useState<ChatModelProvider | "">("");
  const [newKind, setNewKind] = useState<ChatPassKind>("extraction");
  const [editorRevision, setEditorRevision] = useState(0);
  const mode = draft.modes?.find(({ id }) => id === selectedMode) ?? draft.modes?.[0];
  const taskIds = [...new Set([...tasks.map(([id]) => id), ...Object.keys(draft.tasks).filter((id) => !runtimeKind(id))])];
  const [bulk, setBulk] = useState<ChatModelProvider | "">("");
  const refresh = useMutation({
    mutationFn: () => chatModelSettingsApi.read(),
    onSuccess: (settings) => {
      client.setQueryData(chatModelSettingsKey, settings);
      setDraft(settings);
      setEditorRevision((revision) => revision + 1);
    },
  });
  const save = useMutation({
    mutationFn: () => chatModelSettingsApi.save(draft),
    onSuccess: async () => {
      await refresh.mutateAsync().catch(() => undefined);
    },
  });
  const busy = save.isPending || refresh.isPending;
  const validation = draft.modes ? validateSettings(draft) : "";
  const incomplete = Object.values(draft.tasks).some((choice) => !choice.model);
  const validNewTask = /^[a-z0-9](?:[a-z0-9_-]{0,62}[a-z0-9])?$/.test(newTask) && !taskIds.includes(newTask) && !runtimeKind(newTask);

  function change(task: string, choice: ChatModelChoice | undefined) {
    save.reset();
    setDraft((current) => {
      const next = { ...current.tasks };
      if (choice) next[task] = choice;
      else delete next[task];
      return { ...current, tasks: next };
    });
  }

  function applyProvider(provider: ChatModelProvider) {
    save.reset();
    setDraft((current) => ({
      ...current,
      tasks: {
        ...current.tasks,
        ...Object.fromEntries(
          taskIds.map((task) => [
            task,
            current.tasks[task]?.provider === provider ? current.tasks[task] : { provider, model: "" },
          ])
        ),
      },
    }));
  }

  function editMode(next: ChatPassMode) {
    save.reset();
    setDraft((current) => ({
      ...current,
      modes: current.modes.map((item) => (item.id === next.id ? next : item)),
    }));
  }

  function addMode(copy: boolean) {
    if (!mode) return;
    const id = newId("mode");
    const passes = copy ? mode.passes : [newPass("extraction", mode, draft.modes)];
    const next = { id, name: copy ? `${mode.name} copy` : "New mode", passes };
    save.reset();
    setDraft((current) => ({ ...current, modes: [...current.modes, next] }));
    setSelectedMode(id);
  }

  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (!busy && !incomplete && !validation) save.mutate();
      }}
    >
      <details className="space-y-3 rounded-pw-control border border-pw-border-subtle p-3">
        <summary className="cursor-pointer font-medium">Search and SMS models</summary>
        <p>Search and SMS share a decision default. Override individual tasks below. Changes apply to new requests after saving.</p>
        <p className="text-xs text-pw-text-muted">Use default removes an override. Quotation checks follow search classification. A second opinion runs only if configured.</p>
        {runtimeTasks.map(([task, label]) => {
          const current = draft.routes?.[task];
          return (
            <div key={task}>
              <ModelChoice task={task} label={label} choice={draft.tasks[task]} disabled={busy} onChange={change} />
              <p className="mt-1 break-words text-xs text-pw-text-muted">
                Active · {current ? chatModelProviders[current.provider] + " / " + current.model : "Off"}
              </p>
            </div>
          );
        })}
        <button type="submit" className="pw-button" disabled={busy || incomplete || !!validation}>
          Save model settings
        </button>
        {save.isSuccess && refresh.isSuccess && <p role="status">Model choices saved for new requests.</p>}
        {save.error && <p role="alert">{save.error.message}</p>}
        {validation && <p role="status">{validation}</p>}
      </details>
      {mode && (
        <fieldset disabled={busy} className="min-w-0 space-y-3 rounded-pw-control border border-pw-border-subtle p-3">
          <legend className="px-1 font-medium">Analysis modes and passes</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="grid gap-1">
              Edit mode
              <select className={selectClass} value={mode.id} onChange={(event) => setSelectedMode(event.target.value)}>
                {draft.modes.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name || item.id}
                  </option>
                ))}
              </select>
            </label>
            <label className="grid gap-1">
              Active mode
              <select
                className={selectClass}
                value={draft.active_mode}
                onChange={(event) => {
                  save.reset();
                  setDraft({ ...draft, active_mode: event.target.value });
                }}
              >
                {draft.modes.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name || item.id}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label className="grid gap-1">
            Mode name
            <input
              className={selectClass}
              value={mode.name}
              required
              onChange={(event) => editMode({ ...mode, name: event.target.value })}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="pw-button" onClick={() => addMode(false)}>
              Add mode
            </button>
            <button type="button" className="pw-button" onClick={() => addMode(true)}>
              Duplicate mode
            </button>
            <button
              type="button"
              className="pw-button"
              disabled={draft.modes.length <= 1 || draft.active_mode === mode.id}
              onClick={() => {
                const modes = draft.modes.filter((item) => item.id !== mode.id);
                save.reset();
                setDraft({ ...draft, modes });
                setSelectedMode(modes[0].id);
              }}
            >
              Remove mode
            </button>
          </div>
          {mode.passes.map((pass, index) => (
            <PassEditor
              key={`${editorRevision}:${mode.id}:${pass.id}`}
              pass={pass}
              index={index}
              taskIds={taskIds}
              mode={mode}
              catalog={promptCatalog}
              onChange={editMode}
            />
          ))}
          <div className="flex flex-wrap items-end gap-2">
            <label className="grid gap-1">
              Pass type
              <select
                className={selectClass}
                value={newKind}
                onChange={(event) => setNewKind(event.target.value as ChatPassKind)}
              >
                {Object.entries(passLabels).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              className="pw-button"
              onClick={() => {
                const passes = [...mode.passes, newPass(newKind, mode, draft.modes)];
                passes.sort((left, right) => passOrder[left.kind] - passOrder[right.kind]);
                editMode({ ...mode, passes });
              }}
            >
              Add pass
            </button>
          </div>
        </fieldset>
      )}
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1">
          Provider for extraction tasks
          <select
            className={selectClass}
            value={bulk}
            disabled={busy}
            onChange={(event) => setBulk(event.target.value as ChatModelProvider | "")}
          >
            <ProviderOptions />
          </select>
        </label>
        <button
          type="button"
          className="pw-button"
          disabled={busy || !bulk}
          onClick={() => {
            if (bulk) applyProvider(bulk);
          }}
        >
          Apply to extraction tasks
        </button>
      </div>
      {taskIds.map((task) => (
        <ModelChoice
          key={task}
          task={task}
          label={taskLabel(task)}
          choice={draft.tasks[task]}
          citation={citation}
          disabled={busy}
          onChange={change}
        />
      ))}
      {mode && (
        <div className="flex flex-wrap items-end gap-2">
          <label className="grid gap-1">
            New task ID
            <input
              className={selectClass}
              value={newTask}
              disabled={busy}
              maxLength={64}
              onChange={(event) => setNewTask(event.target.value)}
            />
          </label>
          <label className="grid gap-1">
            New task provider
            <select
              className={selectClass}
              value={newProvider}
              disabled={busy}
              onChange={(event) => setNewProvider(event.target.value as ChatModelProvider | "")}
            >
              <ProviderOptions />
            </select>
          </label>
          <button
            type="button"
            className="pw-button"
            disabled={busy || !validNewTask || !newProvider}
            onClick={() => {
              if (!newProvider) return;
              change(newTask, { provider: newProvider, model: "" });
              setNewTask("");
            }}
          >
            Add model task
          </button>
        </div>
      )}
      {(draft.decision_provider || draft.decision_model) && (
        <dl className="grid gap-1 text-pw-text-muted sm:grid-cols-[max-content_1fr] sm:gap-x-3">
          <dt>Decision provider</dt>
          <dd>{draft.decision_provider || "Unavailable"}</dd>
          <dt>Decision model</dt>
          <dd>{draft.decision_model || "Unavailable"}</dd>
        </dl>
      )}
      <div className="flex flex-wrap gap-2">
        <button className="pw-button" type="submit" disabled={busy || incomplete || !!validation}>
          Save settings
        </button>
        <button
          className="pw-button"
          type="button"
          disabled={busy}
          onClick={() => {
            save.reset();
            refresh.mutate();
            void client.invalidateQueries({ queryKey: [...chatModelSettingsKey, "catalog"] });
            void client.invalidateQueries({ queryKey: [...chatModelSettingsKey, "prompts"] });
          }}
        >
          Refresh saved settings
        </button>
      </div>
      {validation && <p role="status">{validation}</p>}
      {incomplete && <p role="status">Select a model for each configured task.</p>}
      {busy && <p role="status">{save.isPending ? "Saving settings…" : "Refreshing settings…"}</p>}
      {save.error && <p role="alert">{save.error.message}</p>}
      {refresh.error && <p role="alert">{refresh.error.message}</p>}
      {save.isSuccess && refresh.isSuccess && <p role="status">Settings saved.</p>}
    </form>
  );
}

function SettingsLoader({ citation }: { citation?: ClaimCitation }) {
  const settings = useQuery({
    queryKey: chatModelSettingsKey,
    queryFn: ({ signal }) => chatModelSettingsApi.read(signal),
    retry: false,
  });
  if (settings.isError)
    return (
      <div className="space-y-2">
        <p role="alert">{settings.error.message}</p>
        <button type="button" className="pw-button" onClick={() => void settings.refetch()}>
          Retry settings
        </button>
      </div>
    );
  if (!settings.data) return <p role="status">Loading model settings…</p>;
  return <SettingsForm initial={settings.data} citation={citation} />;
}

export function ChatModelSettingsDialog({ citation }: { citation?: ClaimCitation }) {
  return (
    <Dialog>
      <DialogTrigger asChild>
        <button type="button" className="pw-button">
          Model settings
        </button>
      </DialogTrigger>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
        <DialogTitle>Chat model settings</DialogTitle>
        <DialogDescription>
          Configure analysis modes, pass order, prompts, and task models.
          {!citation && " Open an exact chat passage to test a model with source text."}
        </DialogDescription>
        <SettingsLoader citation={citation} />
      </DialogContent>
    </Dialog>
  );
}
