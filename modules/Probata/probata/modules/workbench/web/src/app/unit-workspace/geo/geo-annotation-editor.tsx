import { time12, usStamp } from "./geo-display.mjs";
import { useEffect, useRef, useState } from "react";
import type { GeoAnnotation, useGeoAnnotations } from "@/lib/geo-client";
import type { TimelineRow } from "./geo-chronology.mjs";

type Target = GeoAnnotation["targets"][number];
export type NoteTools = ReturnType<typeof useGeoAnnotations> & {
  jump: (target: Target) => void;
  devices: ReadonlyMap<string, string>;
};

const categories = ["Note", "Review", "Needs correction", "Anomaly", "POI", "Concerning place", "Concerning person"];
const name = (kind: string) => (kind === "POI" ? "Place of interest" : kind);

export function SavedNotes({ tools, close }: { tools: NoteTools; close?: () => void }) {
  const [filter, setFilter] = useState("");
  const [q, setQ] = useState("");
  const rows = (tools.list.data ?? []).filter(
    (x) =>
      (!filter ||
        (filter === "Evidence review"
          ? x.evidence
          : filter === "Device assignments"
            ? x.device
            : x.category === filter)) &&
      [x.label, x.person, x.note, x.category, x.device].join(" ").toLowerCase().includes(q.trim().toLowerCase())
  );
  return (
    <div className="gt-saved">
      <div className="pw-geo-row">
        <strong>Saved notes and flags</strong>
        {close && (
          <button type="button" className="pw-geo-btn" onClick={close}>
            Close
          </button>
        )}
      </div>
      <input
        type="search"
        aria-label="Search saved notes"
        placeholder="Label, person or note"
        value={q}
        onChange={(e) => setQ(e.target.value)}
      />
      <select aria-label="Filter saved notes" value={filter} onChange={(e) => setFilter(e.target.value)}>
        <option value="">All saved records</option>
        {["Evidence review", "Device assignments", ...categories].map((x) => (
          <option key={x} value={x}>
            {name(x)}
          </option>
        ))}
      </select>
      {tools.list.isError && (
        <p role="alert">
          Could not load saved records.{" "}
          <button type="button" className="pw-geo-btn" onClick={() => void tools.list.refetch()}>
            Retry
          </button>
        </p>
      )}
      {tools.list.isPending && <p>Loading saved records…</p>}
      {tools.list.isSuccess && !rows.length && <p>No matching notes or flags.</p>}
      {rows.map((item) => (
        <article key={item.entry}>
          <strong>
            {[name(item.category), item.label, item.device, item.evidence && "Evidence review"]
              .filter(Boolean)
              .join(" · ")}
          </strong>
          {item.person && <p>Person · {item.person}</p>}
          {item.note && <p>{item.note}</p>}
          {item.targets.map((t) => (
            <button
              type="button"
              key={t.id}
              className="pw-geo-btn"
              onClick={() => {
                tools.jump(t);
                close?.();
              }}
            >
              {t.kind} · {usStamp(t.at)} ET
            </button>
          ))}
        </article>
      ))}
    </div>
  );
}

type Draft = {
  label: string;
  note: string;
  person: string;
  category: string;
  evidence: boolean;
  second: boolean | null;
};
function readDraft(key: string): Partial<Draft> {
  try {
    return JSON.parse(sessionStorage.getItem(key) || "{}") ?? {};
  } catch {
    return {};
  }
}
function discardDraft(key: string) {
  try {
    sessionStorage.removeItem(key);
  } catch {
    /* Storage may be disabled. */
  }
}
export function AnnotationEditor({
  tools,
  selected,
  cancel,
  saved,
}: {
  tools: NoteTools;
  selected: TimelineRow[];
  cancel: () => void;
  saved: () => void;
}) {
  const key = "propria.gps.draft." + JSON.stringify(selected.map((r) => r.id).sort());
  const prior = useRef(key);
  const [draft] = useState(() => readDraft(key));
  const [category, setCategory] = useState(draft.category ?? "Note");
  const [label, setLabel] = useState(draft.label ?? "");
  const [note, setNote] = useState(draft.note ?? "");
  const [person, setPerson] = useState(draft.person ?? "");
  const [evidence, setEvidence] = useState(draft.evidence ?? false);
  const allPoints = selected.every((r) => r.kind === "point");
  const assigned = selected.filter((r) => tools.devices.get(r.id) === "Device 2").length;
  const [second, setSecond] = useState<boolean | null>(draft.second ?? null);
  useEffect(() => {
    if (prior.current !== key) discardDraft(prior.current);
    prior.current = key;
    if (!label && !note && !person && category === "Note" && !evidence && second === null) {
      discardDraft(key);
      return;
    }
    try {
      sessionStorage.setItem(key, JSON.stringify({ label, note, person, category, evidence, second }));
    } catch {
      /* Keep the active edit when browser storage is unavailable. */
    }
  }, [key, category, label, note, person, evidence, second]);
  const device = !allPoints || second === null ? "" : second ? "Device 2" : "Device 1";
  const busy = tools.save.isPending;
  const valid = category !== "Note" || note.trim() || label.trim() || person.trim() || evidence || device;
  const [attempt, setAttempt] = useState({ signature: "", entry: "" });
  const only = selected.length === 1 ? selected[0] : null;
  return (
    <form
      className="gt-editor"
      onSubmit={(event) => {
        event.preventDefault();
        if (!valid || busy) return;
        const data = { ids: selected.map((r) => r.id), label, note, category, person, device, evidence };
        const signature = JSON.stringify(data);
        const entry = signature === attempt.signature ? attempt.entry : crypto.randomUUID();
        setAttempt({ signature, entry });
        tools.save.mutate(
          { ...data, entry },
          {
            onSuccess: () => {
              discardDraft(key);
              saved();
            },
          }
        );
      }}
    >
      <strong>{only ? only.label + " · " + time12(only.at) + " ET" : selected.length + " records selected"}</strong>
      {only && <small>{[only.item, only.address].filter(Boolean).join(" · ")}</small>}
      <fieldset disabled={busy}>
        <select aria-label="Reason for flag" value={category} onChange={(e) => setCategory(e.target.value)}>
          {categories.map((c) => (
            <option key={c} value={c}>
              {name(c)}
            </option>
          ))}
        </select>
        <input
          aria-label="Short label"
          value={label}
          maxLength={160}
          placeholder="Short label"
          onChange={(e) => setLabel(e.target.value)}
        />
        <input
          aria-label="Associated person"
          value={person}
          maxLength={160}
          placeholder="Associate a person (optional)"
          onChange={(e) => setPerson(e.target.value)}
        />
        <textarea
          aria-label="Note"
          value={note}
          placeholder="Add a note…"
          rows={3}
          maxLength={4000}
          onChange={(e) => setNote(e.target.value)}
        />
        {allPoints && (
          <label className="pw-geo-check">
            <input
              type="checkbox"
              checked={second ?? assigned === selected.length}
              ref={(el) => {
                if (el) el.indeterminate = second === null && assigned > 0 && assigned < selected.length;
              }}
              onChange={(e) => setSecond(e.target.checked)}
            />
            Device 2{second === false ? " · return to Device 1" : ""}
          </label>
        )}
        {allPoints && second !== null && (
          <small>Recalculate visits and paths separately for each device. Original points stay unchanged.</small>
        )}
        {!allPoints && second !== null && <small>Select only points to change devices.</small>}
        <label className="pw-geo-check">
          <input type="checkbox" checked={evidence} onChange={(e) => setEvidence(e.target.checked)} />
          Queue for evidence review
        </label>
        <div className="pw-geo-row">
          <button type="submit" className="pw-geo-btn pw-geo-primary" disabled={!valid || selected.length > 1000}>
            {busy ? "Saving…" : "Save"}
          </button>
          <button
            type="button"
            className="pw-geo-btn"
            onClick={() => {
              discardDraft(key);
              cancel();
            }}
          >
            Cancel
          </button>
        </div>
        {selected.length > 1000 && <small>Save up to 1,000 records at a time.</small>}
        {tools.save.error && <small role="alert">Save failed. {tools.save.error.message}</small>}
      </fieldset>
    </form>
  );
}
