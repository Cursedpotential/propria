import { useImperativeHandle, type Ref, useLayoutEffect, useMemo, useRef, useState } from "react";
import { maxBatch, selectRows, type Batch } from "./geo-explore-model";
import { Bookmark, ChevronDown, ChevronUp, Copy, Info, MousePointer2, Route } from "lucide-react";
import { compactAddress, usStamp, time12, usDate, shortDay, pointText } from "./geo-display.mjs";
import { PointActions } from "./geo-point-actions";
import type { GapPoints } from "@/lib/geo-client";
import { useQuery } from "@tanstack/react-query";
import { GeoMark } from "./geo-mark";
import type { GeoSelection } from "./geo-colors";
import { deviceRows, type TimelineRow } from "./geo-chronology.mjs";
import { AnnotationEditor, SavedNotes, type NoteTools } from "./geo-annotation-editor";

const PAGE = 100;

type GapLookup = (start: string, end: string, signal: AbortSignal) => Promise<GapPoints>;
function GapOptions({
  gap,
  lookup,
  source,
}: {
  gap: NonNullable<TimelineRow["gap"]>;
  lookup: GapLookup;
  source: string;
}) {
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey: ["geo", source, "gap-points", gap.start, gap.end],
    enabled: open,
    staleTime: Infinity,
    queryFn: ({ signal }) => lookup(gap.start, gap.end, signal),
  });
  return (
    <div className="gt-gap-options">
      <button className="gt-copy" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "▾" : "▸"} Before / after
      </button>
      {open &&
        (query.isPending ? (
          <small>Reading points…</small>
        ) : query.isError ? (
          <button className="gt-copy" type="button" onClick={() => void query.refetch()}>
            Retry point lookup
          </button>
        ) : (
          (["before", "after"] as const).map((side) => {
            const fix = query.data[side];
            const label = side === "before" ? "Last point before gap" : "First point after gap";
            const coordinates = pointText(fix?.xy);
            return (
              <div key={side}>
                <span>
                  {label}
                  <small>
                    {coordinates && fix.utc
                      ? new Date(fix.utc).toLocaleString("en-US", {
                          timeZone: "America/New_York",
                          timeZoneName: "short",
                        })
                      : "No recorded point"}
                  </small>
                </span>
                <PointActions coordinates={coordinates} label={label} />
              </div>
            );
          })
        ))}
    </div>
  );
}

function SelectedRecord({ row, position }: { row: TimelineRow; position: string }) {
  const [status, setStatus] = useState("");
  const [manual, setManual] = useState("");
  const time = usStamp(row.at) + " ET";
  const detail = [
    time,
    row.label,
    row.device && "Device " + row.device,
    row.pathTag,
    row.item,
    row.address,
    row.coordinates,
    row.context,
    row.seconds !== undefined && "+" + row.seconds + "s",
    row.meters !== undefined && Math.round(row.meters) + " m",
    row.source ? "Original " + row.source : row.utc && "UTC " + row.utc,
    row.id,
  ]
    .filter(Boolean)
    .join("\t");
  async function copy(value: string, title: string) {
    setManual("");
    try {
      await navigator.clipboard.writeText(value);
      setStatus(title + " copied");
    } catch {
      setManual(value);
      setStatus("Select and copy below");
    }
  }
  return (
    <div className="gt-status">
      <span>{position}</span>
      <span className="gt-time">
        <time title={row.source ?? row.utc}>{time}</time>
        <button
          type="button"
          className="gt-copy"
          title="Copy Eastern timestamp"
          aria-label="Copy Eastern timestamp"
          onClick={() => void copy(time, "Time")}
        >
          <Copy size={14} aria-hidden />
        </button>
      </span>
      <div className="gt-actions">
        <button
          type="button"
          className="gt-copy"
          aria-label="Copy record"
          title="Copy record with time, location, coordinates and source ID"
          onClick={() => void copy(detail, "Record")}
        >
          <Copy size={13} aria-hidden />
          <span>Copy record</span>
        </button>
      </div>
      {status && <small role="status">{status}</small>}
      {manual && (
        <textarea
          readOnly
          value={manual}
          aria-label="Copy manually"
          onFocus={(e) => e.currentTarget.select()}
          ref={(e) => {
            if (e) {
              e.focus();
              e.select();
            }
          }}
        />
      )}
    </div>
  );
}

export function TrackTimeline({
  batchRef,
  rows,
  source,
  lookup,
  selection,
  onSelect,
  busy,
  partial,
  onDetails,
  hidden,
  visiblePane = true,
  tools,
  pairMinutes = 2,
}: {
  batchRef?: Ref<Batch>;
  rows: TimelineRow[];
  source?: string;
  lookup?: GapLookup;
  selection: GeoSelection;
  onSelect: (value: GeoSelection) => void;
  busy: boolean;
  partial: boolean;
  onDetails: () => void;
  hidden: Set<string>;
  visiblePane?: boolean;
  tools?: NoteTools;
  pairMinutes?: number;
}) {
  const [checked, setChecked] = useState(new Map<string, TimelineRow>());
  const [selectMode, setSelectMode] = useState(false);
  const [editing, setEditing] = useState(false);
  const anchor = useRef<string | null>(null);
  const [showSaved, setShowSaved] = useState(false);
  const [message, setMessage] = useState("");
  const marks = useMemo(() => {
    const result = new Map<string, string>();
    for (const note of tools?.list.data ?? []) {
      for (const target of note.targets) {
        const tag = [
          note.category !== "Note" && note.category,
          note.label,
          note.person,
          note.evidence && "Evidence review",
          note.category === "Note" && !note.label && note.note && "Note",
        ]
          .filter(Boolean)
          .join(" · ");
        if (tag && !result.has(target.id)) result.set(target.id, tag);
      }
    }
    return result;
  }, [tools?.list.data]);
  const [edge, setEdge] = useState("");
  const [path, setPath] = useState("");
  const [browse, setBrowse] = useState<{ key: string; page: number } | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const chosen = useMemo(() => {
    const matches = (r: TimelineRow) => r.id === selection?.id && r.kind === selection.kind;
    return rows.find((r) => r.key === edge && matches(r)) ?? rows.find(matches);
  }, [rows, selection, edge]);
  const only = path && chosen?.path === path;
  const visible = useMemo(
    () => (only ? rows.filter((r) => r.path === path) : rows.filter((r) => !hidden.has(r.id) || r.id === chosen?.id)),
    [rows, only, path, hidden, chosen]
  );
  const active = visible.findIndex((r) => r.key === chosen?.key);
  const pointIndices = useMemo(() => visible.flatMap((r, i) => (r.kind === "point" ? [i] : [])), [visible]);
  const first = pointIndices.findIndex((i) => i >= active);
  const cursor = first === -1 ? pointIndices.length : first;
  const prev = pointIndices[cursor - 1];
  const next = pointIndices[cursor + (pointIndices[cursor] === active ? 1 : 0)];
  const selectedKey = chosen?.key ?? "";
  const groups = useMemo(() => deviceRows(visible, pairMinutes), [visible, pairMinutes]);
  const activeGroup = chosen ? groups.findIndex((g) => g.includes(chosen)) : -1;
  const pages = Math.max(1, Math.ceil(groups.length / PAGE));
  const page = Math.min(
    pages - 1,
    browse?.key === selectedKey ? browse.page : Math.max(0, Math.floor(activeGroup / PAGE))
  );
  const clear = () => {
    anchor.current = null;
    setChecked(new Map());
    setEditing(false);
    setSelectMode(false);
  };
  function toggle(row: TimelineRow, range: boolean) {
    if (!tools || tools.save.isPending || row.kind === "gap") return;
    tools.save.reset();
    setShowSaved(false);
    setMessage("");
    const next = new Map(checked);
    const start = visible.findIndex((r) => r.key === anchor.current);
    const end = visible.indexOf(row);
    if (range && start >= 0 && end >= 0) {
      for (const target of visible.slice(Math.min(start, end), Math.max(start, end) + 1)) {
        if (target.kind !== "gap" && (row.kind !== "point" || target.kind === "point") && !next.has(target.id))
          next.set(target.id, target);
      }
    } else {
      if (next.has(row.id)) next.delete(row.id);
      else next.set(row.id, row);
      anchor.current = row.key;
    }
    if (!next.size) setEditing(false);
    setChecked(next);
  }
  useImperativeHandle(
    batchRef,
    () => (kind, ids) => {
      if (!tools || busy || tools.save.isPending) return "Wait for the timeline to finish loading.";
      if (checked.size || editing) return "Finish or clear your current selection first.";
      if (!ids.length || ids.length > maxBatch) return "Choose between 1 and 1,000 records.";
      const batch = selectRows(rows, kind, ids);
      if (batch.size !== ids.length) return "Some records are outside this timeline. Narrow the range and try again.";
      tools.save.reset();
      setShowSaved(false);
      setMessage("");
      setPath("");
      setBrowse(null);
      setChecked(batch);
      setEditing(true);
      return undefined;
    },
    [tools, busy, checked.size, editing, rows]
  );
  const pick = (row: TimelineRow) => {
    if (row.kind === "gap") return;
    setBrowse(null);
    setEdge(row.key);
    onSelect({ kind: row.kind, id: row.id });
  };
  useLayoutEffect(() => {
    const node = list.current;
    if (!node || !visiblePane) return;
    const row = node.querySelector<HTMLElement>('[aria-current="true"]');
    if (!row) {
      node.scrollTop = 0;
      return;
    }
    const top = row.getBoundingClientRect().top - node.getBoundingClientRect().top;
    if (top < 36 || top + row.offsetHeight > node.clientHeight - 24) {
      node.scrollTop += top - node.clientHeight / 2;
    }
  }, [page, active, selectedKey, only, visiblePane]);

  return (
    <div
      className="gt-flow"
      onKeyDown={(e) => {
        if ((e.target as HTMLElement).closest(".gt-popup, input, textarea, select, a")) return;
        if (e.key === "Escape" && !tools?.save.isPending) {
          if (editing) setEditing(false);
          else if (showSaved) setShowSaved(false);
          else clear();
          return;
        }
        if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
        const index = e.key === "ArrowDown" ? next : e.key === "ArrowUp" ? prev : undefined;
        if (index === undefined) return;
        e.preventDefault();
        list.current?.focus({ preventScroll: true });
        pick(visible[index]);
      }}
    >
      <div className="gt-tools gt-nav" role="group" aria-label="Timeline controls">
        <button
          title="Previous GPS point (↑)"
          aria-label="Previous GPS point"
          disabled={prev === undefined}
          onClick={() => pick(visible[prev])}
        >
          <ChevronUp size={15} />
          <span>Prev</span>
        </button>
        <button
          title="Next GPS point (↓)"
          aria-label="Next GPS point"
          disabled={next === undefined}
          onClick={() => pick(visible[next])}
        >
          <ChevronDown size={15} />
          <span>Next</span>
        </button>
        {chosen?.path && (
          <button
            title={only ? "All events" : "Follow path"}
            aria-label={only ? "All events" : "Follow path"}
            aria-pressed={!!only}
            onClick={() => {
              setPath(only ? "" : (chosen.path ?? ""));
              setBrowse(null);
            }}
          >
            <Route size={14} />
            <span>{only ? "All events" : "Follow path"}</span>
          </button>
        )}
        {tools && (
          <>
            <button
              title="Select records for notes, flags and evidence · Ctrl-click to toggle, Shift-click for a range"
              aria-label="Select records"
              aria-pressed={selectMode}
              onClick={() => setSelectMode(!selectMode)}
            >
              <MousePointer2 size={14} />
              <span>Select</span>
            </button>
            <button
              title="Saved notes and flags"
              aria-label="Saved notes and flags"
              aria-pressed={showSaved}
              disabled={!!checked.size}
              onClick={() => {
                setShowSaved(!showSaved);
                setMessage("");
              }}
            >
              <Bookmark size={14} />
              <span>Saved</span>
            </button>
          </>
        )}
        <button title="Details" aria-label="Details" onClick={onDetails}>
          <Info size={14} />
          <span>Details</span>
        </button>
      </div>
      {tools && (checked.size > 0 || selectMode) && (
        <div className="gt-batch">
          {checked.size > 0 ? (
            <>
              <strong>{checked.size} selected</strong>
              <button
                type="button"
                className="gt-copy"
                disabled={tools.save.isPending}
                onClick={() => setEditing(!editing)}
              >
                {editing ? "Hide editor" : "Flag / note / evidence"}
              </button>
            </>
          ) : (
            <span>Click to select · Shift for range</span>
          )}
          <button type="button" className="gt-copy" disabled={tools.save.isPending} onClick={clear}>
            {checked.size ? "Clear" : "Done"}
          </button>
        </div>
      )}
      {message && <small role="status">{message}</small>}
      {tools && (showSaved || (editing && checked.size > 0)) && (
        <div className="gt-popup" role="dialog" aria-label={showSaved ? "Saved records" : "Flag or annotate"}>
          {showSaved ? (
            <SavedNotes tools={tools} close={() => setShowSaved(false)} />
          ) : (
            <AnnotationEditor
              tools={tools}
              selected={Array.from(checked.values())}
              cancel={clear}
              saved={() => {
                setMessage("Saved · " + checked.size + (checked.size === 1 ? " record" : " records"));
                clear();
              }}
            />
          )}
        </div>
      )}
      {tools?.list.isError && (
        <small role="alert">
          Assignments and notes unavailable.{" "}
          <button type="button" className="pw-geo-btn" onClick={() => void tools.list.refetch()}>
            Retry
          </button>
        </small>
      )}
      {chosen && (
        <SelectedRecord
          key={chosen.key}
          row={chosen}
          position={chosen.kind === "point" ? cursor + 1 + " / " + pointIndices.length : chosen.label}
        />
      )}
      {busy ? (
        <small>Reading timeline…</small>
      ) : (
        selection && !chosen && <small>Selection outside the visible records</small>
      )}
      {partial && <small>Partial coverage · some records are unavailable</small>}
      <div
        className="gt-scroll"
        ref={list}
        tabIndex={0}
        aria-label="Timeline in Eastern time. Up and down move by point."
      >
        {groups.slice(page * PAGE, (page + 1) * PAGE).map((group, i) => {
          const day = group[0].at.slice(0, 10);
          return (
            <div key={group[0].key}>
              {(!i || day !== groups[page * PAGE + i - 1][0].at.slice(0, 10)) && (
                <div className="gt-day">
                  {shortDay(day)} {usDate(day)} · ET
                </div>
              )}
              <div className={group.length > 1 ? "gt-pair" : undefined}>
                {group.map((row) => {
                  const elapsed = row.seconds;
                  const delta = !elapsed
                    ? ""
                    : elapsed < 60
                      ? elapsed + "s"
                      : Math.floor(elapsed / 60) + "m" + (elapsed % 60 ? " " + (elapsed % 60) + "s" : "");
                  return (
                    <div key={row.key} className="gt-entry" data-device={row.device} data-marked={checked.has(row.id)}>
                      <div
                        className="gt-row"
                        role={row.kind === "gap" ? undefined : "button"}
                        tabIndex={row.kind === "gap" ? undefined : 0}
                        aria-pressed={tools && row.kind !== "gap" ? checked.has(row.id) : undefined}
                        aria-keyshortcuts={tools && row.kind !== "gap" ? "Control+Enter Shift+Enter" : undefined}
                        data-kind={row.kind}
                        data-edge={row.edge}
                        data-delay={row.longInterval}
                        aria-current={row.key === selectedKey}
                        onClick={(event) => {
                          if (tools && (event.ctrlKey || event.metaKey || event.shiftKey || selectMode)) {
                            toggle(row, event.shiftKey);
                            return;
                          }
                          if (event.detail > 1 || window.getSelection()?.isCollapsed === false) return;
                          pick(row);
                        }}
                        onKeyDown={(event) => {
                          if (row.kind !== "gap" && (event.key === "Enter" || event.key === " ")) {
                            event.preventDefault();
                            if (tools && (event.ctrlKey || event.metaKey || event.shiftKey || selectMode))
                              toggle(row, event.shiftKey);
                            else pick(row);
                          }
                        }}
                        title={[
                          tools && row.kind !== "gap" && "Ctrl-click to select · Shift-click for range",
                          usStamp(row.at) + " ET",
                          row.source ?? row.utc,
                          row.label,
                          row.pathTag,
                          row.item,
                          row.address,
                          row.context,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      >
                        <time>{time12(row.at)}</time>
                        <span className="gt-info">
                          <span className="gt-kind">
                            <GeoMark kind={row.kind} />
                            <b>{row.label}</b>
                            {row.device && !tools?.list.isError && !tools?.list.isPending && (
                              <span className="gt-device">Device {row.device}</span>
                            )}
                            {row.pathTag && (
                              <span className="gt-tag" title="Source path segment">
                                {row.pathTag}
                              </span>
                            )}
                          </span>
                          {row.item && <span className="gt-place">{compactAddress(row.item)}</span>}
                          {row.address && <span className="gt-address">{compactAddress(row.address)}</span>}
                          {marks.has(row.id) && <small className="gt-marked">{marks.get(row.id)}</small>}
                          {row.context && <small>{row.context}</small>}
                          {row.longInterval && <small>Long sampling interval · over 3× path median</small>}
                          {hidden.has(row.id) && <small>Hidden by noise filter</small>}
                        </span>
                        {(delta || (elapsed === 0 && !!row.meters)) && (
                          <span
                            className="gt-delta"
                            title="Elapsed time and straight-line distance from the preceding loaded point on this path"
                          >
                            {delta ? "+" + delta : "Same time"}
                            <small>
                              {(row.meters ?? 0) >= 1609.344
                                ? ((row.meters ?? 0) / 1609.344).toFixed(2) + " mi"
                                : Math.round(row.meters ?? 0).toLocaleString() + " m"}
                            </small>
                          </span>
                        )}
                      </div>
                      {row.kind === "gap" ? (
                        source && lookup && row.gap && <GapOptions gap={row.gap} source={source} lookup={lookup} />
                      ) : (
                        <PointActions
                          coordinates={row.coordinates}
                          label={row.label + " · " + usStamp(row.at) + " ET"}
                        />
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
        {!busy && !visible.length && <p>No visible records in this range.</p>}
      </div>
      {pages > 1 && (
        <div className="gt-tools">
          <button
            className="pw-geo-btn"
            disabled={!page}
            onClick={() => setBrowse({ key: selectedKey, page: page - 1 })}
          >
            ‹
          </button>
          <span>
            Page {page + 1} / {pages}
          </span>
          <button
            className="pw-geo-btn"
            disabled={page + 1 >= pages}
            onClick={() => setBrowse({ key: selectedKey, page: page + 1 })}
          >
            ›
          </button>
          {browse && chosen && (
            <button className="pw-geo-btn" onClick={() => setBrowse(null)}>
              Selection
            </button>
          )}
        </div>
      )}
    </div>
  );
}
