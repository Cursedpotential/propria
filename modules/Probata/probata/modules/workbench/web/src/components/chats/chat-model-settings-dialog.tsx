import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import type { ClaimCitation } from "@/lib/chat-claim-review";
import {
  chatModelProviders,
  chatModelSettingsApi,
  chatModelSettingsKey,
  type ChatModelChoice,
  type ChatModelProvider,
  type ChatModelSettings,
  type ChatPass,
  type ChatPassKind,
  type ChatPassMode,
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
  onChange,
}: {
  pass: ChatPass;
  index: number;
  taskIds: string[];
  mode: ChatPassMode;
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
        {passLabels[pass.kind]} � {taskLabel(pass.task)}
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
      <details className="space-y-2">
        <summary>Prompts and parameters</summary>
        <label className="grid gap-1">
          System prompt
          <textarea
            className={selectClass}
            rows={4}
            maxLength={16000}
            value={pass.system}
            onChange={(event) => change({ system: event.target.value })}
          />
        </label>
        <label className="grid gap-1">
          Prompt
          <textarea
            className={selectClass}
            rows={5}
            maxLength={16000}
            value={pass.prompt}
            onChange={(event) => change({ prompt: event.target.value })}
          />
        </label>
        <p className="text-pw-text-muted">Use {"{{name}}"} in a prompt to insert a variable defined below.</p>
        <ObjectEditor
          label="Variables (JSON object of text values)"
          value={pass.variables}
          textOnly
          onChange={(variables) => change({ variables: variables as Record<string, string> })}
        />
        <ObjectEditor
          label="Model parameters (JSON object)"
          value={pass.parameters}
          onChange={(parameters) => change({ parameters })}
        />
      </details>
    </fieldset>
  );
}

function ObjectEditor({
  label,
  value,
  textOnly = false,
  onChange,
}: {
  label: string;
  value: Record<string, unknown>;
  textOnly?: boolean;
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
            input.setCustomValidity("");
            onChange(parsed as Record<string, unknown>);
          } catch {
            input.setCustomValidity(textOnly ? "Enter a JSON object with text values." : "Enter a JSON object.");
          }
        }}
      />
    </label>
  );
}

function ProviderOptions() {
  return (
    <>
      <option value="">Select provider</option>
      {Object.entries(chatModelProviders).map(([key, label]) => (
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
    queryFn: ({ signal }) => (provider ? chatModelSettingsApi.catalog(provider, signal) : { models: [] }),
    enabled: !!provider,
  });
  const model = choice?.model ?? "";
  const models = catalog.data?.models ?? [];
  const test = useMutation({
    mutationFn: async ({ choice, scope }: { choice: ChatModelChoice; scope: "connection" | "selection" }) =>
      chatModelSettingsApi.test(choice, scope === "selection" ? citation : undefined),
  });
  const canTest = provider !== "openrouter_decisions";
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
            <ProviderOptions />
          </select>
          {catalog.data?.potentially_paid && <span className="text-pw-text-muted">Model usage may incur charges.</span>}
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
            {models.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>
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
            Test connection
          </button>
          {citation && (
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
  const [draft, setDraft] = useState(initial);
  const [selectedMode, setSelectedMode] = useState(initial.active_mode);
  const [newTask, setNewTask] = useState("");
  const [newProvider, setNewProvider] = useState<ChatModelProvider | "">("");
  const [newKind, setNewKind] = useState<ChatPassKind>("extraction");
  const [editorRevision, setEditorRevision] = useState(0);
  const mode = draft.modes?.find(({ id }) => id === selectedMode) ?? draft.modes?.[0];
  const taskIds = [...new Set([...tasks.map(([id]) => id), ...Object.keys(draft.tasks)])];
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
  const validNewTask = /^[a-z0-9](?:[a-z0-9_-]{0,62}[a-z0-9])?$/.test(newTask) && !taskIds.includes(newTask);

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
          Provider for all tasks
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
          Apply to all tasks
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
