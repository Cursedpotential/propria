// Byline: Codex · GPT-6 · 2026-10-21. Business composition of U18's copied Origin UI controls.
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { ReviewBulkMarkChoices } from "@/platform-ui/review-extraction-controls";
import { bulkReviewApi, planReviewMarks, reviewMarks, submitReviewCommands,
  type Choice, type CommandOutcome, type ReviewApi, type ReviewCommand, type ReviewMark,
  type ReviewState, type SavedSelection, type SourcePin } from "@/lib/bulk-review-client";
import type { MatterMode } from "@/lib/shared/types";

const labels: Record<ReviewMark, string> = { hindsight: "Hindsight", known_original: "Known original", evidence_candidate: "Evidence candidate", send_to_surreal: "Send to Surreal" };
const initialChoices: Record<ReviewMark, Choice> = { hindsight: "leave", known_original: "leave", evidence_candidate: "leave", send_to_surreal: "leave" };
type Pending = { commands: ReviewCommand[]; outcomes: CommandOutcome[] };

/** Review a persisted source selection with independent marks and receipt-aware retry.
 * Inputs: exact saved manifest, operating mode, optional API adapter and source-opening callback.
 * Output: paged source list plus donor-backed Leave/Set/Clear controls and individual results.
 * Effects: read state, explicit correction requests and tab-local pending-command recovery only.
 * U02/U04 host this component; key it by saved selection revision when changing membership.
 */
export function BulkReviewPanel({ selection, mode, onOpenSource, api: suppliedApi }: {
  selection: SavedSelection; mode: MatterMode; onOpenSource: (pin: SourcePin) => void; api?: ReviewApi;
}) {
  const api = useMemo(() => suppliedApi ?? bulkReviewApi(mode), [suppliedApi, mode]);
  const recoveryKey = `probata:bulk-review:${mode}:${selection.selection_id}:${selection.revision}`;
  const [states, setStates] = useState<ReviewState[]>([]);
  const [choices, setChoices] = useState(initialChoices);
  const [pending, setPending] = useState<Pending | null>(() => {
    try {
      const raw = sessionStorage.getItem(recoveryKey);
      if (!raw) return null;
      const value = JSON.parse(raw) as Pending;
      if (!Array.isArray(value.commands) || !Array.isArray(value.outcomes) || value.commands.length > 400
        || value.commands.some((c) => !selection.members.some((p) => p.source_version_ref === c.subject?.source_version_ref && p.source_ref === c.subject?.source_ref))) return null;
      return value;
    } catch { return null; }
  });
  const [refused, setRefused] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);
  const [page, setPage] = useState(0);
  const [filter, setFilter] = useState<ReviewMark | "all">("all");
  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all(selection.members.map((p) => api.state(p.source_version_ref))).then((value) => {
      if (active) { setStates(value); setError(null); }
    }).catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : "Review state unavailable"); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [api, selection, reload]);
  const unknown = pending?.commands.some((command) => !pending.outcomes.some((r) => r.command_id === command.command_id && r.status !== "unknown")) ?? false;
  const byVersion = new Map(states.map((state) => [state.subject.source_version_ref, state]));
  const visible = selection.members.filter((p) => filter === "all" || byVersion.get(p.source_version_ref)?.fields[`mark:${filter}`]?.value === true);
  const pageCount = Math.max(1, Math.ceil(visible.length / 10));
  const currentPage = Math.min(page, pageCount - 1);
  const eligible = states.filter((s) => s.evidence_candidate_eligible).length;
  const persistPending = (value: Pending) => {
    // Store command references and edits only, never source bodies. Failure to retain
    // retry identity stops dispatch; changing an unknown command could duplicate it.
    sessionStorage.setItem(recoveryKey, JSON.stringify(value));
    setPending(value);
  };
  const save = async (retry: boolean) => {
    setError(null);
    setBusy(true);
    try {
      const plan = retry && pending ? { commands: pending.commands, refused } : planReviewMarks(selection, states, choices);
      setRefused(plan.refused);
      const before = { commands: plan.commands, outcomes: retry ? pending?.outcomes ?? [] : [] };
      persistPending(before);
      const outcomes = await submitReviewCommands(plan.commands, api, before.outcomes);
      persistPending({ commands: plan.commands, outcomes });
      setChoices(initialChoices);
      setReload((value) => value + 1);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not retain this save for recovery"); }
    finally { setBusy(false); }
  };
  return <section className="min-w-0 space-y-4" aria-label="Saved selection review">
    <header className="space-y-1">
      <h2 className="text-lg font-semibold">Review selected sources</h2>
      <p>{selection.members.length} saved sources from {selection.matched_count} matches. {selection.request.excluded_versions.length} excluded.</p>
      <p className="text-sm text-muted-foreground">Membership stays fixed across pages. Marks do not start processing or send data.</p>
    </header>
    {mode === "DEV" && <p role="status">Saving needs an isolated Dev workspace. Source reading remains available.</p>}
    {loading && <p role="status">Reading saved review marks…</p>}
    {error && <div role="alert"><p>{error}</p><Button variant="outline" onClick={() => setReload((n) => n + 1)}>Reload marks</Button></div>}
    <label className="flex flex-wrap items-center gap-2">Show in saved selection
      <select className="min-h-11 rounded border bg-background px-2 text-foreground" value={filter} onChange={(e) => { setFilter(e.target.value as ReviewMark | "all"); setPage(0); }}>
        <option value="all">All saved sources</option>{reviewMarks.map((mark) => <option key={mark} value={mark}>{labels[mark]}</option>)}
      </select>
    </label>
    <ul className="divide-y" aria-label="Selected sources">
      {visible.slice(currentPage * 10, currentPage * 10 + 10).map((pin) => <li key={pin.source_version_ref} className="space-y-1 py-3">
        <button className="min-h-11 w-full break-all text-left underline underline-offset-4 focus-visible:outline focus-visible:outline-2" onClick={() => onOpenSource(pin)}>{pin.source_ref}</button>
        <p className="text-sm text-muted-foreground">{reviewMarks.filter((m) => byVersion.get(pin.source_version_ref)?.fields[`mark:${m}`]?.value === true).map((m) => labels[m]).join(", ") || "No saved marks"}</p>
      </li>)}
    </ul>
    {!visible.length && <p>No sources match this view. The saved selection is unchanged.</p>}
    <nav aria-label="Selection pages" className="flex flex-wrap items-center gap-3">
      <Button variant="outline" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</Button>
      <span>Page {currentPage + 1} of {pageCount}</span>
      <Button variant="outline" disabled={currentPage + 1 >= pageCount} onClick={() => setPage(currentPage + 1)}>Next</Button>
    </nav>
    <fieldset disabled={busy || unknown || loading || !!error || mode !== "LIVE"} className="min-w-0">
      <ReviewBulkMarkChoices selectionSummary={`Changes apply to all ${selection.members.length} saved sources, including other pages and sources hidden by this view. ${eligible} eligible for Evidence candidate.`}
        marks={reviewMarks.map((mark) => ({ id: mark, label: labels[mark], choice: choices[mark],
          description: mark === "evidence_candidate" ? "For later evidence review. Ineligible sources are reported separately." : undefined,
          setDisabledReason: mark === "evidence_candidate" && eligible === 0 ? "No verified primary sources in this selection" : undefined }))}
        onChoiceChange={(mark, choice) => setChoices((old) => ({ ...old, [mark]: choice }))}>
        <Button onClick={() => void save(false)} disabled={!selection.members.length || Object.values(choices).every((v) => v === "leave")}>Save marks for {selection.members.length} sources</Button>
      </ReviewBulkMarkChoices>
    </fieldset>
    {unknown && <div role="status" className="space-y-2"><p>Some save outcomes are unknown. Reconcile those unchanged commands before making another edit.</p><Button disabled={busy || mode !== "LIVE"} onClick={() => void save(true)}>Reconcile unknown saves</Button></div>}
    {busy && <p role="status">Saving independent review changes…</p>}
    {pending && <div aria-live="polite"><p>{pending.outcomes.filter((r) => r.status === "applied").length} changes saved; {pending.outcomes.filter((r) => r.status === "rejected").length} rejected; {pending.outcomes.filter((r) => r.status === "unknown").length} unknown.</p>
      <ul>{pending.outcomes.filter((r) => r.detail).map((r) => <li key={r.command_id} className="break-words">{pending.commands.find((c) => c.command_id === r.command_id)?.subject.source_ref}: {r.detail}</li>)}</ul>
    </div>}
    {!!refused.length && <ul aria-label="Skipped changes">{refused.map((reason, index) => <li key={index} className="break-words">{reason}</li>)}</ul>}
  </section>;
}
