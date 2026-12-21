import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import type { ClaimCitation } from "@/lib/chat-claim-review";
import {
  chatModelProviders, chatModelSettingsApi, chatModelSettingsKey,
  type ChatModelChoice, type ChatModelProvider, type ChatModelSettings,
} from "@/lib/chat-model-settings";

const tasks = [
  ["extraction", "Extraction"],
  ["omission", "Omission review"],
  ["classification", "Classification"],
  ["attribution", "Attribution"],
] as const;
const selectClass = "min-w-0 rounded-pw-control border border-pw-border-subtle bg-pw-surface px-2 py-1";

function ProviderOptions() {
  return (
    <>
      <option value="">Select provider</option>
      {Object.entries(chatModelProviders).map(([key, label]) => (
        <option key={key} value={key}>{label}</option>
      ))}
    </>
  );
}

function ModelChoice({
  task, label, choice, citation, disabled, onChange,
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
    queryFn: ({ signal }) => provider ? chatModelSettingsApi.catalog(provider, signal) : { models: [] },
    enabled: !!provider,
  });
  const model = choice?.model ?? "";
  const models = catalog.data?.models ?? [];
  const test = useMutation({
    mutationFn: async ({ choice, scope }: { choice: ChatModelChoice; scope: "connection" | "selection" }) =>
      chatModelSettingsApi.test(choice, scope === "selection" ? citation : undefined),
  });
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
          <select className={selectClass} value={provider ?? ""} onChange={(event) => {
            const next = event.target.value as ChatModelProvider | "";
            change(next ? { provider: next, model: "" } : undefined);
          }}>
            <ProviderOptions />
          </select>
        </label>
        <label className="grid min-w-0 gap-1">
          Model
          <select className={selectClass} value={model} disabled={!provider || catalog.isLoading}
            onChange={(event) => { if (provider) change({ provider, model: event.target.value }); }}>
            <option value="">{catalog.isLoading ? "Loading catalog…" : "Select model"}</option>
            {model && !models.includes(model) && <option value={model}>{model} (saved)</option>}
            {models.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
        </label>
      </div>
      {catalog.error && <p role="alert">{catalog.error.message}</p>}
      {catalog.isSuccess && models.length === 0 && <p role="status">No models are available from this provider.</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="pw-button" disabled={!model}
          onClick={() => { if (choice) test.mutate({ choice, scope: "connection" }); }}>
          Test connection
        </button>
        {citation && (
          <button type="button" className="pw-button" disabled={!model}
            onClick={() => { if (choice) test.mutate({ choice, scope: "selection" }); }}>
            Test model on selected passage
          </button>
        )}
      </div>
      {test.isPending && <p role="status">Testing {test.variables?.choice.model}…</p>}
      {currentResult && test.error && <p role="alert">{test.error.message}</p>}
      {currentResult && test.data && <p role={test.data.ok ? "status" : "alert"}>{test.data.detail}</p>}
    </fieldset>
  );
}

function SettingsForm({ initial, citation }: { initial: ChatModelSettings; citation?: ClaimCitation }) {
  const client = useQueryClient();
  const [draft, setDraft] = useState(initial);
  const [bulk, setBulk] = useState<ChatModelProvider | "">("");
  const refresh = useMutation({
    mutationFn: () => chatModelSettingsApi.read(),
    onSuccess: (settings) => {
      client.setQueryData(chatModelSettingsKey, settings);
      setDraft(settings);
    },
  });
  const save = useMutation({
    mutationFn: () => chatModelSettingsApi.save(draft),
    onSuccess: async () => { await refresh.mutateAsync().catch(() => undefined); },
  });
  const busy = save.isPending || refresh.isPending;
  const incomplete = Object.values(draft.tasks).some((choice) => !choice.model);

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
        ...Object.fromEntries(tasks.map(([task]) => [
          task,
          current.tasks[task]?.provider === provider ? current.tasks[task] : { provider, model: "" },
        ])),
      },
    }));
  }

  return (
    <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); save.mutate(); }}>
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1">
          Provider for all tasks
          <select className={selectClass} value={bulk} disabled={busy}
            onChange={(event) => setBulk(event.target.value as ChatModelProvider | "")}>
            <ProviderOptions />
          </select>
        </label>
        <button type="button" className="pw-button" disabled={busy || !bulk}
          onClick={() => { if (bulk) applyProvider(bulk); }}>
          Apply to all tasks
        </button>
      </div>
      {tasks.map(([task, label]) => (
        <ModelChoice key={task}
          task={task} label={label} choice={draft.tasks[task]} citation={citation} disabled={busy} onChange={change} />
      ))}
      {(draft.decision_provider || draft.decision_model) && (
        <dl className="grid gap-1 text-pw-text-muted sm:grid-cols-[max-content_1fr] sm:gap-x-3">
          <dt>Decision provider</dt><dd>{draft.decision_provider || "Unavailable"}</dd>
          <dt>Decision model</dt><dd>{draft.decision_model || "Unavailable"}</dd>
        </dl>
      )}
      <div className="flex flex-wrap gap-2">
        <button className="pw-button" type="submit" disabled={busy || incomplete}>Save settings</button>
        <button className="pw-button" type="button" disabled={busy} onClick={() => {
          save.reset();
          refresh.mutate();
          void client.invalidateQueries({ queryKey: [...chatModelSettingsKey, "catalog"] });
        }}>
          Refresh saved settings
        </button>
      </div>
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
  if (settings.isError) return (
    <div className="space-y-2">
      <p role="alert">{settings.error.message}</p>
      <button type="button" className="pw-button" onClick={() => void settings.refetch()}>Retry settings</button>
    </div>
  );
  if (!settings.data) return <p role="status">Loading model settings…</p>;
  return <SettingsForm initial={settings.data} citation={citation} />;
}

export function ChatModelSettingsDialog({ citation }: { citation?: ClaimCitation }) {
  return (
    <Dialog>
      <DialogTrigger asChild><button type="button" className="pw-button">Model settings</button></DialogTrigger>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
        <DialogTitle>Chat model settings</DialogTitle>
        <DialogDescription>
          Choose a model for each analysis task.
          {!citation && " Open an exact chat passage to test a model with source text."}
        </DialogDescription>
        <SettingsLoader citation={citation} />
      </DialogContent>
    </Dialog>
  );
}
