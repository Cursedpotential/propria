import { useLayoutEffect, useMemo, useRef, useState } from "react";
import type { GeoSelection } from "./geo-colors";
import type { TimelineRow } from "./geo-chronology.mjs";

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
}: {
  rows: TimelineRow[];
  selection: GeoSelection;
  onSelect: (value: GeoSelection) => void;
  busy: boolean;
  partial: boolean;
  onDetails: () => void;
  hidden: Set<string>;
  visiblePane?: boolean;
}) {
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
  const pages = Math.max(1, Math.ceil(visible.length / PAGE));
  const page = Math.min(pages - 1, browse?.key === selectedKey ? browse.page : Math.max(0, Math.floor(active / PAGE)));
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
        <button className="pw-geo-btn" onClick={onDetails}>
          Details
        </button>
      </div>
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
        {visible.slice(page * PAGE, (page + 1) * PAGE).map((row, i) => {
          const day = row.at.slice(0, 10);
          const elapsed = row.seconds;
          const delta = elapsed === undefined ? "" : elapsed < 60 ? elapsed + "s" : Math.floor(elapsed / 60) + "m";
          return (
            <div key={row.key}>
              {(!i || day !== visible[page * PAGE + i - 1].at.slice(0, 10)) && <div className="gt-day">{day} · ET</div>}
              <button
                className="gt-row"
                data-kind={row.kind}
                data-edge={row.edge}
                data-delay={row.longInterval}
                disabled={row.kind === "gap"}
                aria-current={row.key === selectedKey}
                onClick={() => pick(row)}
                title={row.at + " ET · " + row.item}
              >
                <time>{row.at.slice(11, 19)}</time>
                <span>
                  <b>{row.kind === "point" ? row.item : row.label}</b>
                  {row.kind !== "point" && <small>{row.item}</small>}
                  {row.longInterval && <small>Long interval · over 3× path median</small>}
                  {hidden.has(row.id) && <small>Hidden by noise filter</small>}
                </span>
                {delta && (
                  <span className="gt-delta" title="Elapsed since previous loaded point in this path">
                    +{delta}
                    <small>{Math.round(row.meters ?? 0).toLocaleString()} m</small>
                  </span>
                )}
              </button>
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
