import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { listMatters } from "@/lib/api-client";
import { chatClaimQueueKey, chatClaimReviewHref } from "@/lib/chat-claim-review";
import { humanMessagePreviewApi } from "@/lib/human-message-preview";
import { humanPreviewScope, type MessageSelectionGroup } from "@/lib/human-message-preview-model";
import { normalizedMessageRecordHref } from "@/lib/message-ai-scope";
import { AppLink } from "@/lib/router-compat";

export function HumanMessagePreviewDialog({ groups }: { groups: MessageSelectionGroup[] }) {
  const scope = humanPreviewScope(groups);
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [sourceIds, setSourceIds] = useState<string[]>([]);
  const [matter, setMatter] = useState("");
  const [approveSource, setApproveSource] = useState(false);
  const [runId, setRunId] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [approveStage, setApproveStage] = useState(false);
  const [staged, setStaged] = useState<string[]>([]);

  const matters = useQuery({
    queryKey: ["human-message-review-matters"],
    queryFn: () => listMatters(100, 0, "LIVE"),
    enabled: open && !runId,
    retry: false,
  });
  const start = useMutation({
    mutationFn: () => humanMessagePreviewApi.start(sourceIds, matter, approveSource),
    onSuccess: (receipt) => setRunId(receipt.run_id),
  });
  const run = useQuery({
    queryKey: ["human-message-preview", runId],
    queryFn: ({ signal }) => humanMessagePreviewApi.read(runId, signal),
    enabled: open && !!runId,
    refetchInterval: ({ state }) =>
      state.status === "error" ||
      ["completed", "failed", "canceled", "terminated", "timed_out"].includes(state.data?.state ?? "")
        ? false
        : 2500,
    retry: false,
  });
  const readings = run.data?.preview?.candidates ?? [];
  const stage = useMutation({
    mutationFn: () =>
      humanMessagePreviewApi.stage(
        runId,
        selected,
        readings.map((item) => item.preview_id),
        approveStage
      ),
    onSuccess: async (receipt) => {
      setStaged(receipt.candidate_ids);
      await client.invalidateQueries({ queryKey: chatClaimQueueKey });
    },
  });

  function freezeSelection() {
    if (scope.reason) return;
    setSourceIds([...scope.ids]);
    setMatter("");
    setApproveSource(false);
    setRunId("");
    setSelected([]);
    setApproveStage(false);
    setStaged([]);
    start.reset();
    stage.reset();
  }

  function openDialog() {
    if (!runId && !sourceIds.length) freezeSelection();
    setOpen(true);
  }

  const activeMatters = matters.data?.data.filter((item) => item.status === "active") ?? [];
  const busy = start.isPending || stage.isPending;
  const running =
    !!runId && !["completed", "failed", "canceled", "terminated", "timed_out"].includes(run.data?.state ?? "");
  return (
    <>
      <button
        className="mw-control"
        type="button"
        disabled={!!scope.reason && !runId && !sourceIds.length}
        title={scope.reason ?? "Preview attributed claims and events from selected normalized messages"}
        onClick={openDialog}
      >
        {runId ? "Analysis preview" : "Analyze selection"}
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Human message evidence preview</DialogTitle>
            <DialogDescription>
              Normalized message selections only, using the active extraction mode. Reselect raw or mixed selections in
              the normalized timeline. A preview does not establish truth or create graph records.
            </DialogDescription>
          </DialogHeader>
          <section className="space-y-2" aria-label="Frozen selection">
            <p>{sourceIds.length} frozen normalized messages (must belong to one conversation).</p>
            {runId && <p>Matter: {activeMatters.find((item) => item.id === matter)?.title ?? matter}</p>}
            <details>
              <summary>Exact selected message identities</summary>
              <ul className="max-h-32 overflow-y-auto break-all text-sm">
                {sourceIds.map((id) => (
                  <li key={id}>{id}</li>
                ))}
              </ul>
            </details>
            {scope.reason && !runId && <p>{scope.reason}</p>}
            {!busy && !running && !scope.reason && (
              <button type="button" className="pw-button" onClick={freezeSelection}>
                Use current selection for a new preview
              </button>
            )}
          </section>
          {!runId && (
            <section className="space-y-3" aria-label="Authorize preview scope">
              <label className="grid gap-1">
                Matter
                <select
                  className="pw-input"
                  value={matter}
                  onChange={(event) => {
                    setMatter(event.target.value);
                    setApproveSource(false);
                  }}
                  disabled={busy}
                >
                  <option value="">Choose a registered matter</option>
                  {activeMatters.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.title}
                    </option>
                  ))}
                </select>
              </label>
              {matters.isPending && <p role="status">Loading matters.</p>}
              {matters.isError && <p role="alert">{matters.error.message}</p>}
              {matters.isSuccess && !activeMatters.length && (
                <p role="status">No active registered matter is available.</p>
              )}
              <label className="flex gap-2 items-start">
                <input
                  type="checkbox"
                  checked={approveSource}
                  onChange={(event) => setApproveSource(event.target.checked)}
                  disabled={busy}
                />
                I approve this exact source selection and matter for model-assisted preview. No candidates are saved
                yet.
              </label>
              <button
                type="button"
                className="pw-button"
                disabled={!matter || !approveSource || busy || !sourceIds.length}
                onClick={() => start.mutate()}
              >
                {start.isPending ? "Starting preview…" : "Generate preview"}
              </button>
              {start.error && <p role="alert">{start.error.message}</p>}
            </section>
          )}
          {runId && (
            <section className="space-y-3" aria-label="Select proposed readings">
              <p role="status">
                {run.data?.state === "completed"
                  ? `${readings.length} proposed readings`
                  : `Preview: ${run.data?.state ?? "running"}`}
              </p>
              {run.error && (
                <>
                  <p role="alert">{run.error.message}</p>
                  <button type="button" className="pw-button" onClick={() => void run.refetch()}>
                    Check preview again
                  </button>
                </>
              )}
              {run.data?.preview?.issues.length ? (
                <details>
                  <summary>Coverage and model limitations</summary>
                  <ul>
                    {run.data.preview.issues.map((issue) => (
                      <li key={issue}>{issue}</li>
                    ))}
                  </ul>
                </details>
              ) : null}
              {!staged.length && readings.length > 0 && (
                <>
                  <p>
                    Choose up to 100 readings to send to the existing P3 review queue. They remain pending until
                    separately reviewed.
                  </p>
                  <ol className="space-y-2">
                    {readings.map((item) => (
                      <li key={item.preview_id} className="rounded-pw-control border border-pw-border-subtle p-2">
                        <label className="flex gap-2 items-start">
                          <input
                            type="checkbox"
                            checked={selected.includes(item.preview_id)}
                            disabled={busy}
                            onChange={(event) => {
                              const checked = event.target.checked;
                              setSelected((previous) =>
                                checked
                                  ? [...previous, item.preview_id]
                                  : previous.filter((itemId) => itemId !== item.preview_id)
                              );
                              setApproveStage(false);
                            }}
                          />
                          <span>
                            <strong>
                              {item.candidate_type === "event_candidate" ? "Reported event" : "Attributed claim"}
                            </strong>{" "}
                            | {item.form}
                            <br />
                            {item.statement}
                          </span>
                        </label>
                        <p className="text-sm">
                          {item.knowledge_basis} | {item.uncertainty} | classification{" "}
                          {item.classification_check ?? "unverified"} | attribution{" "}
                          {item.attribution_check ?? "unverified"}
                        </p>
                        <details className="break-all text-sm">
                          <summary>Exact source span</summary>
                          <p>
                            {item.anchor.raw_id} | {item.anchor.source_version} | [{item.anchor.cp_start},{" "}
                            {item.anchor.cp_end})
                          </p>
                          <p>
                            {item.anchor.source_id} | {item.anchor.revision}
                          </p>
                          <a
                            className="underline"
                            href={normalizedMessageRecordHref(item.anchor.source_id)}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Open exact message record
                          </a>
                        </details>
                      </li>
                    ))}
                  </ol>
                  <label className="flex gap-2 items-start">
                    <input
                      type="checkbox"
                      checked={approveStage}
                      disabled={busy}
                      onChange={(event) => setApproveStage(event.target.checked)}
                    />
                    I approve saving the selected source-pinned readings as pending candidates for P3 review.
                  </label>
                  <button
                    type="button"
                    className="pw-button"
                    disabled={!selected.length || selected.length > 100 || !approveStage || busy}
                    onClick={() => stage.mutate()}
                  >
                    Send {selected.length} selected readings to P3
                  </button>
                  {stage.error && <p role="alert">{stage.error.message}</p>}
                </>
              )}
              {staged.length > 0 && (
                <div role="status">
                  <p>{staged.length} pending candidates saved. No claim or event has been published.</p>
                  <ul>
                    {staged.map((id, index) => (
                      <li key={id}>
                        <AppLink className="underline" href={chatClaimReviewHref(id)}>
                          Open review {index + 1}
                        </AppLink>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
