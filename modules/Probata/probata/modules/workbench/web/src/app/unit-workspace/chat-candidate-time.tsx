import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { chatClaimApi } from "@/lib/chat-claim-review";
import type { components } from "@/lib/generated/platform-api";
import { typeLabel } from "@/lib/labels";

type Candidate = components["schemas"]["ChatCandidate"] & { occurrence_year?: number | null };
type Detail = Exclude<Awaited<ReturnType<typeof chatClaimApi.detail>>, { candidate_type: "behavior_observation" }> & { occurrence_year?: number | null };

// Compare calendar dates at the recorded offset. Converting a late evening
// statement to UTC first can move it across the reviewer's cutoff.
function statementStamp(value: unknown) {
  if (!value || typeof value !== "object" || !("said_at" in value)) return null;
  const stamp = value.said_at;
  return typeof stamp === "string" && /^\d{4}-\d{2}-\d{2}T.+(?:Z|[+-]\d{2}:\d{2})$/.test(stamp)
    && Number.isFinite(Date.parse(stamp)) ? stamp : null;
}

function yearComparison(year: number, cutoff: string) {
  if (!cutoff) return "";
  const limit = Number(cutoff.slice(0, 4));
  if (year > limit) return " · After cutoff";
  if (year < limit || cutoff.endsWith("-12-31")) return " · By cutoff";
  return " · Year alone cannot resolve this cutoff";
}

function ClockRows({ detail, cutoff }: { detail: Detail; cutoff: string }) {
  const turns = new Map(detail.pieces.map((piece) => [piece.turn, statementStamp(piece.time)] as const));
  const times = (detail.semantic ?? []).flatMap((reading) => reading.times ?? []);
  const years = new Set([detail.occurrence_year, ...(detail.semantic ?? []).map((reading) => reading.occurrence_year)]
    .filter((year): year is number => typeof year === "number" && Number.isInteger(year)));
  function wording(clock: string) {
    return times.filter((time) => time.clock === clock && time.text).map((time, index) => (
      <p key={index}>
        <q>{time.text}</q> · {typeLabel(time.precision)}
        {time.relationship && time.relationship !== "unknown" && " · " + typeLabel(time.relationship)}
        {time.uncertainty && time.uncertainty !== "unknown" && " · " + typeLabel(time.uncertainty)}
      </p>
    ));
  }
  return (
    <dl className="grid gap-2" aria-live="polite">
      <div>
        <dt className="ag-type">Reported occurrence</dt>
        <dd>
          {years.size ? Array.from(years, (year) => (
            <p key={year}>{year} · Year precision{yearComparison(year, cutoff)}</p>
          )) : <p>No resolved date in this draft</p>}
          {wording("occurrence")}
        </dd>
      </div>
      <div>
        <dt className="ag-type">Statement recorded</dt>
        <dd>
          {!turns.size && <p>Timestamp unavailable</p>}
          {Array.from(turns, ([turn, stamp]) => (
            <div key={turn}>
              <p>Turn {turn + 1} · {stamp ? <time dateTime={stamp}>{stamp.replace("T", " ")}</time> : "Timestamp unavailable"}</p>
              {cutoff && stamp && (
                <p><strong>{stamp.slice(0, 10) > cutoff ? "Recorded later · Hindsight only" : "Recorded by cutoff"}</strong></p>
              )}
            </div>
          ))}
        </dd>
      </div>
      <div>
        <dt className="ag-type">Who knew and when</dt>
        <dd>
          {wording("discovery")}
          <p>No verified person-specific discovery time in this draft.</p>
        </dd>
      </div>
    </dl>
  );
}

export function ChatCandidateTime({ candidate }: { candidate: Candidate }) {
  const [open, setOpen] = useState(false);
  const [cutoff, setCutoff] = useState("");
  const query = useQuery({
    queryKey: ["chat-claim-candidate", candidate.id],
    queryFn: ({ signal }) => chatClaimApi.detail(candidate.id, signal),
    enabled: open,
    retry: false,
    staleTime: 60_000,
  });
  const detail = query.data;
  const source = candidate.citation;
  return (
    <details className="min-w-0" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer">Compare dates</summary>
      {open && (
        <div className="mt-2 grid gap-2">
          <label>
            As of date{" "}
            <input type="date" value={cutoff} max="9999-12-31" onChange={(event) => setCutoff(event.target.value)} />
          </label>
          <p className="pw-summary-description">Includes the full day at the source’s recorded offset. A message alone cannot establish who knew.</p>
          {query.isError ? (
            <div role="alert">
              Could not reopen the source.{" "}
              <button className="pw-button" type="button" onClick={() => void query.refetch()}>Retry</button>
            </div>
          ) : !detail ? (
            <p role="status">Reading source dates…</p>
          ) : detail.candidate_type === "behavior_observation" || detail.id !== candidate.id
            || detail.citation.package_id !== source.package_id || detail.citation.version_id !== source.version_id
            || detail.citation.occurrence_id !== source.occurrence_id || detail.citation.chunk_id !== source.chunk_id
            || detail.exact_text !== candidate.exact_text ? (
            <p role="alert">Source mismatch. Reopen the candidate before comparing dates.</p>
          ) : (
            <ClockRows detail={detail} cutoff={cutoff} />
          )}
        </div>
      )}
    </details>
  );
}
