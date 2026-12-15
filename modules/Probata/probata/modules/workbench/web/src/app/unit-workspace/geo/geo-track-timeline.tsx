import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { GeoMark } from "./geo-mark";
import type { GeoSelection } from "./geo-colors";
import { deviceRows, type TimelineRow } from "./geo-chronology.mjs";
import { AnnotationEditor, SavedNotes, type NoteTools } from "./geo-annotation-editor";

const PAGE = 100;

export function TrackTimeline({
  rows,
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
  rows: TimelineRow[];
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
  const [showSaved, setShowSaved] = useState(false);
  const [message, setMessage] = useState("");
  const marks = useMemo(() => {
    const result = new Map<string,string>();
    for (const note of tools?.list.data ?? []) {
      for (const target of note.targets) {
        const tag = [note.category !== "Note" && note.category, note.label, note.person, note.evidence && "Evidence review",
          note.category === "Note" && !note.label && note.note && "Note"].filter(Boolean).join(" · ");
        if (tag && !result.has(target.id)) result.set(target.id, tag);
      }
    }
    return result;
  }, [tools?.list.data]);
  const [edge, setEdge] = useState("");
  const [path, setPath] = useState("");
  const [copy, setCopy] = useState("");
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
  const page = Math.min(pages - 1, browse?.key === selectedKey ? browse.page : Math.max(0, Math.floor(activeGroup / PAGE)));
  const pick = (row: TimelineRow) => {
    if (row.kind === "gap") return;
    setBrowse(null);
    setEdge(row.key);
    setCopy("");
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
        if ((e.target as HTMLElement).closest(".gt-popup")) return;
        if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
        const index = e.key === "ArrowDown" ? next : e.key === "ArrowUp" ? prev : undefined;
        if (index === undefined) return;
        e.preventDefault();
        list.current?.focus({ preventScroll: true });
        pick(visible[index]);
      }}
    >
      <div className="gt-tools">
        <button className="pw-geo-btn" disabled={prev === undefined} onClick={() => pick(visible[prev])}>
          ↑ Prev
        </button>
        <button className="pw-geo-btn" disabled={next === undefined} onClick={() => pick(visible[next])}>
          Next ↓
        </button>
        {chosen?.path && (
          <button
            className="pw-geo-btn"
            aria-pressed={!!only}
            onClick={() => {
              setPath(only ? "" : (chosen.path ?? ""));
              setBrowse(null);
            }}
          >
            {only ? "All events" : "Follow path"}
          </button>
        )}
        {tools && (
          <button type="button" className="pw-geo-btn" aria-pressed={showSaved} disabled={checked.size > 0}
            onClick={() => { setShowSaved(!showSaved); setMessage(""); }}>
            Saved{tools.list.data?.length ? " " + tools.list.data.length : ""}
          </button>
        )}
        <button className="pw-geo-btn" onClick={onDetails}>
          Details
        </button>
      </div>
      {message && <small role="status">{message}</small>}
      {tools && (showSaved || checked.size > 0) && (
        <div className="gt-popup" role="dialog" aria-label={showSaved ? "Saved records" : "Flag or annotate"}>
          {showSaved ? <SavedNotes tools={tools} close={() => setShowSaved(false)} /> : (
            <AnnotationEditor tools={tools} selected={Array.from(checked.values())}
              cancel={() => setChecked(new Map())}
              saved={() => { setMessage("Saved · " + checked.size + (checked.size === 1 ? " record" : " records")); setChecked(new Map()); }} />
          )}
        </div>
      )}
      {chosen && (
        <div className="gt-status">
          <span>{chosen.kind === "point" ? cursor + 1 + " / " + pointIndices.length : chosen.label}</span>
          <button
            className="gt-copy"
            title="Copy selected timestamp"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(chosen.at + " ET");
                setCopy(chosen.key);
              } catch {
                setCopy("error");
              }
            }}
          >
            {chosen.at} ET · {copy === chosen.key ? "Copied" : copy === "error" ? "Copy failed" : "Copy"}
          </button>
        </div>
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
              {(!i || day !== groups[page * PAGE + i - 1][0].at.slice(0, 10)) && <div className="gt-day">{day} · ET</div>}
              <div className={group.length > 1 ? "gt-pair" : undefined}>
                {group.map((row) => {
                  const elapsed = row.seconds;
                  const delta = !elapsed ? "" : elapsed < 60 ? elapsed + "s" : Math.floor(elapsed / 60) + "m" +
                    (elapsed % 60 ? " " + (elapsed % 60) + "s" : "");
                  return (
                    <div key={row.key} className="gt-entry" data-device={row.device} data-marked={checked.has(row.id)}>
                      {tools && row.kind !== "gap" && (
                        <input type="checkbox" aria-label={`Flag or annotate ${row.label} at ${row.at} ET`}
                          checked={checked.has(row.id)} disabled={tools.save.isPending}
                          onChange={(e) => {
                            tools.save.reset();
                            setShowSaved(false);
                            setMessage("");
                            const next = new Map(checked);
                            if (e.target.checked) next.set(row.id,row);
                            else next.delete(row.id);
                            setChecked(next);
                          }} />
                      )}
                      <button
                        className="gt-row"
                        data-kind={row.kind}
                        data-edge={row.edge}
                        data-delay={row.longInterval}
                        disabled={row.kind === "gap"}
                        aria-current={row.key === selectedKey}
                        onClick={() => pick(row)}
                        title={[row.at + " ET", row.label, row.pathTag, row.item, row.address, row.context].filter(Boolean).join(" · ")}
                      >
                        <time>{row.at.slice(11, 19)}</time>
                        <span className="gt-info">
                          <span className="gt-kind">
                            <GeoMark kind={row.kind} />
                            <b>{row.label}</b>
                            {row.device && <span className="gt-device">Device {row.device}</span>}
                            {row.pathTag && <span className="gt-tag" title="Source path segment">{row.pathTag}</span>}
                          </span>
                          {row.item && <span className="gt-place">{row.item}</span>}
                          {row.address && <span className="gt-address">{row.address}</span>}
                          {marks.has(row.id) && <small className="gt-marked">{marks.get(row.id)}</small>}
                          {row.context && <small>{row.context}</small>}
                          {row.longInterval && <small>Long sampling interval · over 3× path median</small>}
                          {hidden.has(row.id) && <small>Hidden by noise filter</small>}
                        </span>
                        {(delta || (elapsed === 0 && !!row.meters)) && (
                          <span className="gt-delta" title="Elapsed time and straight-line distance from the preceding loaded point on this path">
                            {delta ? "+" + delta : "Same time"}
                            <small>{(row.meters ?? 0) >= 1609.344 ? ((row.meters ?? 0) / 1609.344).toFixed(2) + " mi" : Math.round(row.meters ?? 0).toLocaleString() + " m"}</small>
                          </span>
                        )}
                      </button>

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
