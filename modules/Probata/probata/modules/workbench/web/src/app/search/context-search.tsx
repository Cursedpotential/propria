import { useState } from "react";
import { ChatModelSettingsDialog } from "@/components/chats/chat-model-settings-dialog";
import { apiFetch } from "@/lib/api-client";
import { Button } from "@/components/ui/button";

const fields = {
  name: "Rule name",
  description: "Description",
  surface_hints: "Index terms",
  positive_criteria: "Include when",
  exclusion_criteria: "Exclude when",
  sender: "Speaker",
  recipient: "Recipient",
  date_from: "From (ISO time)",
  date_to: "Until (ISO time)",
  aliases: "Aliases",
  variants: "Spelling variants",
  references: "References",
  temporal_axes: "Time axes",
};
type Key = keyof typeof fields;
type Rule = Partial<Record<Key, string | string[]>> & {
  class_id: string;
  fuzzy_match: boolean;
};
type Turn = {
  id: string;
  date: string;
  sender: string;
  recipients: string[];
  body: string;
};
type Hit = Turn & {
  reason: string;
  confidence?: number;
  open_url: string;
  context: Turn[];
};
type Results = {
  matched_items: Hit[];
  unclear_items: Hit[];
  excluded_items: Hit[];
  query_plan: {
    provider: string;
    bulk_model: string;
    definitions?: { name: string; status: string; kind: string }[];
  };
  coverage: {
    candidate_pool: number;
    offset: number;
    more: boolean;
    terms_checked: string[];
    terms_skipped: number;
    page_size?: number;
    term_counts?: { term: string; index_hits: number; retained: number }[];
    scope_status: Record<string, { available: boolean; count?: number }>;
  };
};
const base = "/v1/search/ontology-classes";
const blank: Rule = { class_id: "", fuzzy_match: true };
const input = "block w-full rounded border bg-pw-surface p-2";

export function ContextSearch({ initial }: { initial: string }) {
  const [rules, setRules] = useState<Rule[]>([]);
  const [rule, setRule] = useState<Rule>(blank);
  const [words, setWords] = useState(initial);
  const [result, setResult] = useState<Results>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [dirty, setDirty] = useState(false);
  async function refresh() {
    setRules((await apiFetch<{ items: Rule[] }>(base)).items);
  }
  function load(next: Rule) {
    setRule(next);
    setDirty(false);
    setResult(undefined);
    setWords(
      (current) =>
        current ||
        String(
          next.positive_criteria || next.description || next.name || initial,
        ),
    );
  }
  function edit(next: Rule) {
    setRule(next);
    setDirty(true);
    setResult(undefined);
    setNotice("");
  }
  async function perform(fn: () => Promise<void>) {
    setBusy(true);
    setResult(undefined);
    setNotice("");
    try {
      await fn();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Search unavailable");
    } finally {
      setBusy(false);
    }
  }
  const path = base + "/" + encodeURIComponent(rule.class_id);
  async function save() {
    const data = { ...rule, class_id: rule.class_id || crypto.randomUUID() };
    for (const k of Object.keys(fields) as Key[]) {
      const value = data[k];
      if (typeof value === "string") {
        if (["aliases", "variants", "references", "temporal_axes"].includes(k))
          data[k] = value
            .split(",")
            .map((x) => x.trim())
            .filter(Boolean);
        else if (!value.trim()) delete data[k];
      }
    }
    const saved = await apiFetch<Rule>(rule.class_id ? path : base, {
      method: rule.class_id ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    load(saved);
    await refresh();
    setNotice("Saved " + saved.class_id);
  }
  async function run(offset = 0) {
    setResult(
      await apiFetch<Results>("/v1/search/precision", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: words.trim(),
          ontology_class_id: rule.class_id || undefined,
          limit: 10,
          offset,
        }),
      }),
    );
  }
  return (
    <details
      className="rounded border p-3 text-sm"
      onToggle={(e) => {
        // Nested rule, coverage and thread disclosures share this event.
        if (e.target !== e.currentTarget || !e.currentTarget.open) return;
        void refresh().catch((error: unknown) => {
          setNotice(error instanceof Error ? error.message : "Saved meanings unavailable");
        });
      }}
    >
      <summary className="cursor-pointer font-medium">
        Contextual search · Indexed messages
      </summary>
      <div className="my-2 flex flex-wrap items-center gap-2">
        <ChatModelSettingsDialog />
        <span className="text-pw-text-muted">Choose providers and models for search and SMS.</span>
      </div>
      <fieldset disabled={busy} className="mt-3 space-y-3">
        <form
          className="flex items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!busy && !dirty && words.trim()) void perform(run);
          }}
        >
          <label className="flex-1">
            Ask about a conversation
            <input
              className={input}
              value={words}
              placeholder="What happened, who said it, and to whom?"
              onChange={(e) => {
                setWords(e.target.value);
                setResult(undefined);
              }}
            />
          </label>
          <Button type="submit" disabled={dirty || !words.trim()}>
            Search in context
          </Button>
        </form>
        {dirty && <p>Save or discard your edits to search.</p>}
        <label>
          Saved meaning (optional)
          <select
            className={input}
            value={rule.class_id}
            onChange={(e) =>
              load(rules.find((r) => r.class_id === e.target.value) || blank)
            }
          >
            <option value="">Use my question alone</option>
            {rules.map((r) => (
              <option key={r.class_id} value={r.class_id}>
                {r.name}
              </option>
            ))}
          </select>
        </label>
        <details>
          <summary className="cursor-pointer">
            Save or edit a reusable meaning
          </summary>
          {dirty && (
            <Button
              onClick={() =>
                load(rules.find((r) => r.class_id === rule.class_id) || blank)
              }
            >
              Discard edits
            </Button>
          )}
          <p>Separate multiple terms, variants and references with commas.</p>
          <div className="grid gap-2 sm:grid-cols-2">
            {(Object.keys(fields) as Key[]).map((k) => (
              <label key={k}>
                {fields[k]}
                <input
                  className={input}
                  value={String(rule[k] ?? "")}
                  onChange={(e) => edit({ ...rule, [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
          <label>
            <input
              type="checkbox"
              checked={rule.fuzzy_match}
              onChange={(e) => edit({ ...rule, fuzzy_match: e.target.checked })}
            />{" "}
            Include nearby spellings
          </label>
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={!String(rule.name || "").trim()}
              onClick={() => perform(save)}
            >
              Save rule
            </Button>
            {rule.class_id && (
              <Button
                variant="outline"
                onClick={() =>
                  perform(async () => {
                    await apiFetch(path, { method: "DELETE" });
                    load(blank);
                    await refresh();
                  })
                }
              >
                Hide rule
              </Button>
            )}
          </div>
        </details>
      </fieldset>
      <p role="status">{busy ? "Working…" : notice}</p>
      {result && (
        <>
          <p>
            {result.query_plan.provider} · {result.query_plan.bulk_model} ·
            Review candidates
          </p>
          {result.query_plan.definitions?.map((d) => (
            <p key={d.name}>
              {d.name} · {d.status} · {d.kind}
            </p>
          ))}
          <p>
            Partial coverage · Indexed SMS · Reviewed {result.coverage.page_size ?? 0} on this page of{" "}
            {result.coverage.candidate_pool} candidates. Offset {result.coverage.offset}. Checked{" "}
            {result.coverage.terms_checked.length} index queries. Skipped{" "}
            {result.coverage.terms_skipped} terms.
            {result.coverage.offset > 0 && (
              <Button
                variant="outline"
                onClick={() => perform(() => run(result.coverage.offset - 10))}
              >
                Previous 10
              </Button>
            )}
            {result.coverage.more && (
              <Button
                variant="outline"
                onClick={() => perform(() => run(result.coverage.offset + 10))}
              >
                Next 10
              </Button>
            )}
          </p>
          <p>
            {Object.entries(result.coverage.scope_status)
              .map(
                ([k, v]) => k + " " + (v.available ? v.count : "unavailable"),
              )
              .join(" · ")}
          </p>
          <details>
            <summary className="cursor-pointer">Review index queries</summary>
            {result.coverage.term_counts ? (
              <table className="w-full text-left">
                <thead><tr><th>Index query</th><th>Hits</th><th>After spelling check</th></tr></thead>
                <tbody>
                  {result.coverage.term_counts.map(({ term, index_hits, retained }) => (
                    <tr key={term}><td>{term}</td><td>{index_hits}</td><td>{retained}</td></tr>
                  ))}
                </tbody>
              </table>
            ) : <p>{result.coverage.terms_checked.join(", ")}</p>}
            <p>One message can occur under multiple terms. Only this page was classified. Chat and claim results are separate.</p>
          </details>
          {(["matched_items", "unclear_items", "excluded_items"] as const).map(
            (group) => (
              <section key={group} className="mt-3">
                <h3 className="font-semibold capitalize">
                  {group.split("_")[0]} ({result[group].length})
                </h3>
                {result[group].map((hit) => (
                  <article key={hit.id} className="border-t py-2">
                    <p>
                      {hit.date} · {hit.sender} →{" "}
                      {(hit.recipients || []).join(", ")}
                    </p>
                    <p className="whitespace-pre-wrap">{hit.body}</p>
                    <p>
                      {hit.reason}
                      {typeof hit.confidence === "number" &&
                        ` · Model confidence ${Math.round(hit.confidence * 100)}%`}
                    </p>
                    <a
                      className="underline"
                      href={hit.open_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Open record
                    </a>
                    <details>
                      <summary>Thread context</summary>
                      {hit.context.map((t) => (
                        <p
                          key={t.id}
                          className={t.id === hit.id ? "font-bold" : ""}
                        >
                          {t.date} · {t.sender} · {t.body}
                        </p>
                      ))}
                    </details>
                  </article>
                ))}
              </section>
            ),
          )}
        </>
      )}
    </details>
  );
}
