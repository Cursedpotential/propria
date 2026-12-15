/** Always-visible range controls, independent month focus and optional filters. */
import { usDate } from "./geo-display.mjs";
import { clipFocus } from "./geo-chronology.mjs";
import { useId, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { GeoHome, GeoLocationChoice, GeoQueryResult } from "@/lib/geo-client";
import { homePoint, NIGHT_LABELS, VISIT_TYPES, WEEKDAYS, type NightLabel, type ScopeState } from "./geo-scope";

const HOURS = Array.from({ length: 25 }, (_, h) => h);
const pad = (h: number) => `${String(h).padStart(2, "0")}:00`;

type Period = "day" | "week" | "month" | "quarter" | "year";
const PERIODS: Array<[Period | "all", string]> = [
  ["day", "Day"],
  ["week", "Week"],
  ["month", "Month"],
  ["quarter", "3 months"],
  ["year", "Year"],
  ["all", "All"],
];
/** The series bucket that suits each window (owner 2026-11-11: a week charted by day, not one monthly bar). */
const CHART_FOR: Record<Period, ScopeState["bucket"]> = {
  day: "day",
  week: "day",
  month: "day",
  quarter: "week",
  year: "month",
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const iso = (d: Date) => d.toISOString().slice(0, 10);
const utc = (day: string) => new Date(`${day}T00:00:00Z`);
/** First day of the calendar period holding `day`: the day, its Monday, the 1st of its month, quarter or year. */
function periodStart(day: string, unit: Period): string {
  const d = utc(day);
  if (unit === "week") d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  else if (unit === "month") d.setUTCDate(1);
  else if (unit === "quarter") {
    d.setUTCDate(1);
    d.setUTCMonth(d.getUTCMonth() - (d.getUTCMonth() % 3));
  } else if (unit === "year") {
    d.setUTCDate(1);
    d.setUTCMonth(0);
  }
  return iso(d);
}
/** The start moved by `n` whole periods. */
function shiftPeriod(start: string, unit: Period, n: number): string {
  const d = utc(start);
  if (unit === "day") d.setUTCDate(d.getUTCDate() + n);
  else if (unit === "week") d.setUTCDate(d.getUTCDate() + 7 * n);
  else if (unit === "month") d.setUTCMonth(d.getUTCMonth() + n);
  else if (unit === "quarter") d.setUTCMonth(d.getUTCMonth() + 3 * n);
  else d.setUTCFullYear(d.getUTCFullYear() + n);
  return iso(d);
}
const periodEnd = (start: string, unit: Period) => {
  const d = utc(shiftPeriod(start, unit, 1));
  d.setUTCDate(d.getUTCDate() - 1);
  return iso(d);
};
/** A period's name: "May 1, 2024", "Apr 29 – May 5, 2024", "May 2024", "Apr – Jun 2024", "2024". */
function periodLabel(start: string, unit: Period): string {
  const d = utc(start),
    y = d.getUTCFullYear(),
    m = d.getUTCMonth();
  if (unit === "day") return `${MONTHS[m]} ${d.getUTCDate()}, ${y}`;
  if (unit === "week") {
    const e = utc(periodEnd(start, "week"));
    return `${MONTHS[m]} ${d.getUTCDate()} – ${MONTHS[e.getUTCMonth()]} ${e.getUTCDate()}, ${e.getUTCFullYear()}`;
  }
  if (unit === "month") return `${MONTHS[m]} ${y}`;
  if (unit === "quarter") return `${MONTHS[m]} – ${MONTHS[m + 2]} ${y}`;
  return String(y);
}

/** One searchable picker over the visited locations: real address first, Google name beside it, visit count. */
function PlaceSearch({
  choices,
  onPick,
}: {
  choices: GeoLocationChoice[];
  onPick: (choice: GeoLocationChoice) => void;
}) {
  const [q, setQ] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const listId = useId();
  const matches = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return [];
    return choices
      .filter((c) =>
        [c.address, c.google_place_name, c.place_name, c.google_address].some((t) => t?.toLowerCase().includes(needle))
      )
      .slice(0, 12);
  }, [q, choices]);
  return (
    <div className="pw-geo-search">
      <input
        type="search"
        value={q}
        placeholder="Search place or address"
        role="combobox"
        aria-expanded={matches.length > 0}
        aria-controls={listId}
        aria-activedescendant={matches.length ? listId + "-" + Math.min(activeIndex, matches.length - 1) : undefined}
        onChange={(e) => {
          setQ(e.target.value);
          setActiveIndex(0);
        }}
        aria-label="Places"
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            e.stopPropagation();
            setActiveIndex((i) => Math.max(0, Math.min(matches.length - 1, i + (e.key === "ArrowDown" ? 1 : -1))));
          }
          if (e.key === "Enter") {
            e.preventDefault();
            e.stopPropagation();
            const match = matches[Math.min(activeIndex, matches.length - 1)];
            if (match) {
              onPick(match);
              setQ("");
            }
          }
          if (e.key === "Escape") {
            e.stopPropagation();
            setQ("");
          }
        }}
      />
      {matches.length > 0 && (
        <ul role="listbox" id={listId}>
          {matches.map((c, i) => (
            <li role="option" aria-selected={i === activeIndex} id={listId + "-" + i} key={c.loc_key}>
              <button
                type="button"
                onClick={() => {
                  onPick(c);
                  setQ("");
                }}
              >
                <strong>{c.address ?? c.google_address ?? c.place_name ?? c.loc_key}</strong>
                <span>
                  {c.google_place_name && c.google_place_name !== c.address ? `${c.google_place_name} · ` : ""}
                  {c.visits} visits
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {q.trim() && !matches.length ? (
        <span role="status" className="pw-geo-muted">
          No matching visited places
        </span>
      ) : null}
    </div>
  );
}

interface AddressHit {
  address: string;
  point?: { coordinates: [number, number] } | null;
  records?: number;
  sources?: string[];
}
/** The radius centre picker: every address any recorded point, visit spot or Google place resolved to (GET
 * /api/geo/address-search), plus the visited places, so a GPS fix's address can be the centre (owner 2026-11-11). */
function AddressSearch({
  choices,
  onPick,
}: {
  choices: GeoLocationChoice[];
  onPick: (lat: number, lng: number, label: string) => void;
}) {
  const [q, setQ] = useState("");
  const needle = q.trim().toLowerCase();
  const search = useQuery({
    queryKey: ["geo", "address-search", needle],
    enabled: needle.length >= 3,
    staleTime: 300_000,
    retry: false,
    queryFn: async ({ signal }) => {
      const r = await fetch(`/api/geo/address-search?q=${encodeURIComponent(needle)}&limit=12`, {
        credentials: "same-origin",
        signal,
        headers: { Accept: "application/json" },
      });
      if (!r.ok) throw new Error("Address search failed (" + r.status + "). Try again.");
      return (await r.json()) as AddressHit[];
    },
  });
  const local =
    needle.length >= 2
      ? choices
          .filter((c) =>
            [c.address, c.google_place_name, c.place_name, c.google_address].some((t) =>
              t?.toLowerCase().includes(needle)
            )
          )
          .slice(0, 6)
      : [];
  const seen = new Set(local.map((c) => (c.address ?? "").toLowerCase()));
  const remote =
    needle.length >= 3 ? (search.data ?? []).filter((h) => h.point && !seen.has(h.address.toLowerCase())) : [];
  return (
    <div className="pw-geo-search pw-geo-grow">
      <input
        type="search"
        value={q}
        placeholder="Address, place or home base"
        onChange={(e) => setQ(e.target.value)}
        aria-label="Radius centre"
      />
      {search.error ? (
        <p role="alert" className="pw-geo-error">
          {String(search.error.message)}
        </p>
      ) : null}
      {(local.length > 0 || remote.length > 0 || search.isFetching) && (
        <ul role="listbox">
          {local.map((c) => (
            <li key={c.loc_key}>
              <button
                type="button"
                onClick={() => {
                  if (c.lat !== null && c.lat !== undefined && c.lng !== null && c.lng !== undefined) {
                    onPick(c.lat, c.lng, c.address ?? c.google_place_name ?? c.loc_key);
                    setQ("");
                  }
                }}
              >
                <strong>{c.address ?? c.google_address ?? c.place_name ?? c.loc_key}</strong>
                <span>visited place · {c.visits} visits</span>
              </button>
            </li>
          ))}
          {remote.map((h) => (
            <li key={h.address}>
              <button
                type="button"
                onClick={() => {
                  const [lng, lat] = h.point!.coordinates;
                  onPick(lat, lng, h.address);
                  setQ("");
                }}
              >
                <strong>{h.address}</strong>
                <span>
                  {(h.sources ?? []).includes("google") ? "Google place" : "resolved address"}
                  {h.records ? ` · ${h.records} records` : ""}
                </span>
              </button>
            </li>
          ))}
          {search.isFetching ? (
            <li>
              <span className="pw-geo-search-busy">Searching…</span>
            </li>
          ) : null}
        </ul>
      )}
    </div>
  );
}

/** The chart is a viewport over the applied query. It has no date or fetch setter. */
function LoadedStrip({
  start,
  end,
  days,
  focus,
  pick,
}: {
  start: string;
  end: string;
  days: GeoQueryResult["days"];
  focus?: string;
  pick: (key?: string) => void;
}) {
  const [mode, setMode] = useState<"week" | "month">("month");
  const unit = focus ? (focus.length === 7 ? "month" : "week") : mode;
  const bins = useMemo(() => {
    const key = (day: string) => (unit === "month" ? day.slice(0, 7) : periodStart(day, "week"));
    const sums = new Map<string, number>();
    for (const d of days) {
      const day = d.day.slice(0, 10);
      if (day < start || day > end) continue;
      const id = key(day);
      sums.set(id, (sums.get(id) ?? 0) + d.visits);
    }
    const list: Array<{ id: string; label: string; n: number; caption: string }> = [];
    for (let d = periodStart(start, unit); d <= end; d = shiftPeriod(d, unit, 1)) {
      const id = key(d);
      const range = clipFocus(start, end, id);
      if (!range) continue;
      const label =
        unit === "month"
          ? MONTHS[Number(d.slice(5, 7)) - 1] + (d.endsWith("-01-01") || !list.length ? " " + d.slice(2, 4) : "")
          : usDate(range.start).slice(0, 5);
      list.push({ id, label, n: sums.get(id) ?? 0, caption: usDate(range.start) + " – " + usDate(range.end) });
    }
    return list;
  }, [start, end, days, unit]);
  const max = Math.max(1, ...bins.map((b) => b.n));
  const active = bins.findIndex((b) => b.id === focus);
  const change = (next: "month" | "week") => {
    setMode(next);
    const day = clipFocus(start, end, focus)?.start ?? start;
    pick(next === "month" ? day.slice(0, 7) : periodStart(day, "week"));
  };
  return (
    <div className="gt-zoom">
      <div className="gt-zoom-tools">
        <strong>Zoom</strong>
        {(["month", "week"] as const).map((m) => (
          <button type="button" key={m} aria-pressed={unit === m && !!focus} onClick={() => change(m)}>
            {m === "month" ? "Month" : "Week"}
          </button>
        ))}
        <button
          type="button"
          aria-label={"Previous loaded " + unit}
          disabled={active <= 0}
          onClick={() => pick(bins[active - 1]?.id)}
        >
          ‹
        </button>
        <span aria-live="polite">{bins[active]?.caption ?? "Full range"}</span>
        <button
          type="button"
          aria-label={"Next loaded " + unit}
          disabled={active >= bins.length - 1}
          onClick={() => pick(bins[active + 1]?.id)}
        >
          ›
        </button>
        {focus && (
          <button type="button" onClick={() => pick()}>
            Full range
          </button>
        )}
      </div>
      <div className="pw-geo-strip" role="group" aria-label={"Visits per loaded " + unit}>
        <div style={{ minWidth: bins.length * (unit === "month" ? 40 : 35) }}>
          <div className="pw-geo-strip-bars">
            {bins.map((b) => (
              <button
                key={b.id}
                type="button"
                className={focus === b.id ? "is-on gt-focus" : focus ? undefined : "is-on"}
                title={b.caption + " · " + b.n + " visits"}
                aria-label={b.caption + ", " + b.n + " visits"}
                aria-pressed={focus === b.id}
                ref={(el) => {
                  if (el && focus === b.id) {
                    const parent = el.closest(".pw-geo-strip");
                    if (parent) {
                      const rect = el.getBoundingClientRect(),
                        outer = parent.getBoundingClientRect();
                      if (rect.left < outer.left || rect.right > outer.right)
                        parent.scrollLeft += rect.left - outer.left - outer.width / 2 + rect.width / 2;
                    }
                  }
                }}
                onClick={() => pick(b.id === focus ? undefined : b.id)}
              >
                <span aria-hidden="true" style={{ height: (b.n ? Math.max(6, (b.n / max) * 100) : 0) + "%" }} />
              </button>
            ))}
          </div>
          <div className="pw-geo-strip-years" aria-hidden="true">
            {bins.map((b, i) => (
              <span key={b.id} style={{ left: (i / bins.length) * 100 + "%" }}>
                {b.label}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

const count = (n: number, noun: string) => `${n.toLocaleString()} ${noun}${n === 1 ? "" : "s"}`;
/** The cleared filters (dates and series bucket kept). */
const NO_FILTERS: Partial<ScopeState> = {
  hourFrom: null,
  hourTo: null,
  weekdays: [],
  locKeys: [],
  near: null,
  home: "any",
  types: [],
  minMin: null,
  maxMin: null,
  overnightOnly: false,
  lateOnly: false,
  night: "",
};

export function GeoScopeBar({
  scope: applied,
  onChange,
  first,
  last,
  choices,
  homes,
  counts,
  fetching = false,
  focus,
  onFocusMonth,
}: {
  focus?: string;
  onFocusMonth?: (month?: string) => void;
  scope: ScopeState;
  onChange: (next: ScopeState) => void;
  first: string;
  last: string;
  choices: GeoLocationChoice[];
  homes: GeoHome[];
  counts?: GeoQueryResult;
  fetching?: boolean;
}) {
  const [pending, setPending] = useState<Partial<ScopeState>>({});
  const appliedKey = JSON.stringify(applied);
  const [previousApplied, setPreviousApplied] = useState(appliedKey);
  if (previousApplied !== appliedKey) {
    setPreviousApplied(appliedKey);
    setPending({});
  }
  const scope: ScopeState = { ...applied, ...pending };
  const validDay = (day: string) => {
    const t = Date.parse(day + "T00:00:00Z");
    return Number.isFinite(t) && new Date(t).toISOString().slice(0, 10) === day;
  };
  const validation =
    !validDay(scope.start) || !validDay(scope.end)
      ? "Enter two complete dates."
      : scope.start < first.slice(0, 10) || scope.end > last.slice(0, 10)
        ? "Choose dates within this source."
        : scope.start > scope.end
          ? "Start date must be on or before end date."
          : (scope.minMin !== null && scope.minMin < 0) || (scope.maxMin !== null && scope.maxMin < 0)
            ? "Stay length cannot be negative."
            : scope.minMin !== null && scope.maxMin !== null && scope.minMin > scope.maxMin
              ? "Minimum stay must not exceed maximum stay."
              : "";
  const set = (patch: Partial<ScopeState>) => setPending((prev) => ({ ...prev, ...patch }));
  const dirty = (Object.keys(pending) as Array<keyof ScopeState>).some(
    (k) => JSON.stringify(pending[k]) !== JSON.stringify(applied[k])
  );
  const apply = () => {
    if (validation) return;
    if (dirty) {
      setAnchorDay(scope.start);
      onChange(scope);
    }
    setPending({});
  };
  const [unit, setUnit] = useState<Period>("month");
  const [anchorDay, setAnchorDay] = useState<string | null>(null);
  const [miles, setMiles] = useState(0.5);
  const [open, setOpen] = useState(false);
  const firstDay = first.slice(0, 10),
    lastDay = last.slice(0, 10);
  const clampS = (d: string) => (d < firstDay ? firstDay : d),
    clampE = (d: string) => (d > lastDay ? lastDay : d);
  const goTo = (start: string, u: Period, anchor = start) => {
    const next = { start: clampS(start), end: clampE(periodEnd(start, u)), bucket: CHART_FOR[u] };
    setAnchorDay(clampS(anchor));
    setUnit(u);
    set(next);
  };
  // What the window is right now: one calendar period (clamped to the record's ends), the whole record, or a custom range.
  const isPeriod = (u: Period) => {
    const st = periodStart(scope.start, u);
    return scope.start === clampS(st) && scope.end === clampE(periodEnd(st, u)) && periodStart(scope.end, u) === st;
  };
  const whole = scope.start === firstDay && scope.end === lastDay;
  const current: Period | null = whole
    ? null
    : ((["day", "week", "month", "quarter", "year"] as Period[]).find(isPeriod) ?? null);
  const stepUnit = current ?? unit;
  const focusedDay = anchorDay && anchorDay >= scope.start && anchorDay <= scope.end ? anchorDay : scope.start;
  const here = periodStart(focusedDay, stepUnit);
  const prevStart = shiftPeriod(here, stepUnit, -1),
    nextStart = shiftPeriod(here, stepUnit, 1);
  const byKey = useMemo(() => new Map(choices.map((c) => [c.loc_key, c])), [choices]);
  const toggle = (list: string[], value: string) =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
  const active = [
    scope.hourFrom !== null,
    scope.weekdays.length > 0,
    scope.locKeys.length > 0,
    scope.near !== null,
    scope.home !== "any",
    scope.types.length > 0,
    scope.minMin !== null || scope.maxMin !== null,
    scope.overnightOnly,
    scope.lateOnly,
    scope.night !== "",
  ].filter(Boolean).length;
  const arrival = scope.hourFrom === null ? "any" : scope.hourFrom === 22 && scope.hourTo === 7 ? "night" : "custom";
  // Pills are keyed by their distinct removal patches: different places can have the same displayed address.
  // × edits the draft; the change waits for Apply like any other edit.
  const pills: Array<[string, Partial<ScopeState>]> = [
    ...(scope.hourFrom !== null && scope.hourTo !== null
      ? [
          [
            arrival === "night" ? "Night arrivals" : `Arrivals ${pad(scope.hourFrom)}–${pad(scope.hourTo)}`,
            { hourFrom: null, hourTo: null },
          ] as [string, Partial<ScopeState>],
        ]
      : []),
    ...(scope.night
      ? [
          [NIGHT_LABELS.find((n) => n[0] === scope.night)?.[1] ?? scope.night, { night: "" as NightLabel }] as [
            string,
            Partial<ScopeState>,
          ],
        ]
      : []),
    ...(scope.home !== "any"
      ? [
          [
            scope.home === "only" ? "Home" : scope.home === "unknown" ? "Home unknown" : "Away",
            { home: "any" as const },
          ] as [string, Partial<ScopeState>],
        ]
      : []),
    ...(scope.minMin !== null || scope.maxMin !== null
      ? [
          [`Stay ${scope.minMin ?? 0}–${scope.maxMin ?? "∞"} min`, { minMin: null, maxMin: null }] as [
            string,
            Partial<ScopeState>,
          ],
        ]
      : []),
    ...scope.locKeys.map(
      (key) =>
        [
          byKey.get(key)?.address ?? byKey.get(key)?.google_place_name ?? key,
          { locKeys: scope.locKeys.filter((k) => k !== key) },
        ] as [string, Partial<ScopeState>]
    ),
    ...(scope.near
      ? [[`Within ${scope.near.miles} mi of ${scope.near.label}`, { near: null }] as [string, Partial<ScopeState>]]
      : []),
    ...(scope.weekdays.length
      ? [[scope.weekdays.map((d) => d.slice(0, 3)).join(", "), { weekdays: [] }] as [string, Partial<ScopeState>]]
      : []),
    ...(scope.types.length
      ? [
          [scope.types.map((t) => t.replaceAll("_", " ").toLowerCase()).join(", "), { types: [] }] as [
            string,
            Partial<ScopeState>,
          ],
        ]
      : []),
    ...(scope.overnightOnly ? [["Overnights", { overnightOnly: false }] as [string, Partial<ScopeState>]] : []),
    ...(scope.lateOnly ? [["Late nights", { lateOnly: false }] as [string, Partial<ScopeState>]] : []),
  ];
  const c = counts;
  return (
    <section
      className="pw-geo-card pw-geo-bar"
      aria-label="Date range and filters"
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          setOpen(false);
          return;
        }
        if (e.key === "Enter" && (e.target as HTMLElement).tagName === "INPUT") {
          e.preventDefault();
          apply();
        }
      }}
    >
      <div className="pw-geo-row gt-range">
        <strong>Load range</strong>
        <div className="pw-geo-seg" role="group" aria-label="Date period">
          {PERIODS.map(([period, name]) => (
            <button
              type="button"
              key={period}
              aria-pressed={period === "all" ? whole : current === period}
              onClick={() => {
                const anchor = whole ? (anchorDay ?? lastDay) : focusedDay;
                if (period === "all") {
                  setAnchorDay(anchor);
                  set({ start: firstDay, end: lastDay, bucket: "month" });
                } else {
                  goTo(periodStart(anchor, period), period, anchor);
                }
              }}
            >
              {name}
            </button>
          ))}
        </div>
        <div className="gt-step" role="group" aria-label="Move the date range">
          <button
            type="button"
            className="pw-geo-btn pw-geo-icon"
            aria-label="Previous period"
            disabled={whole || periodEnd(prevStart, stepUnit) < firstDay}
            onClick={() => goTo(prevStart, stepUnit)}
          >
            ‹
          </button>
          <span className="pw-geo-period-label" aria-live="polite">
            {whole ? "All dates" : current ? periodLabel(here, current) : "Custom"}
          </span>
          <button
            type="button"
            className="pw-geo-btn pw-geo-icon"
            aria-label="Next period"
            disabled={whole || nextStart > lastDay}
            onClick={() => goTo(nextStart, stepUnit)}
          >
            ›
          </button>
        </div>
        <div className="pw-geo-row gt-range-inputs">
          {(["start", "end"] as const).map((key) => {
            const name = key === "start" ? "From" : "To";
            const parts = scope[key].split("-");
            return (
              <fieldset key={key} className="gt-date" aria-label={name}>
                <span className="pw-geo-muted">{name}</span>
                {["Month", "Day", "Year"].map((unit, index) => {
                  const slot = [1, 2, 0][index];
                  const values =
                    slot === 0
                      ? Array.from({ length: Number(lastDay.slice(0, 4)) - Number(firstDay.slice(0, 4)) + 1 }, (_, i) =>
                          String(Number(firstDay.slice(0, 4)) + i)
                        )
                      : Array.from({ length: slot === 1 ? 12 : 31 }, (_, i) => String(i + 1).padStart(2, "0"));
                  return (
                    <select
                      key={unit}
                      value={parts[slot]}
                      aria-label={name + " " + unit}
                      onChange={(e) => {
                        const next = [...parts];
                        next[slot] = e.target.value;
                        set({ [key]: next.join("-") });
                      }}
                    >
                      {values.map((v) => (
                        <option key={v} value={v}>
                          {slot === 1 ? MONTHS[Number(v) - 1] : v}
                        </option>
                      ))}
                    </select>
                  );
                })}
              </fieldset>
            );
          })}
          <button type="button" className="pw-geo-btn pw-geo-primary" disabled={!dirty || !!validation} onClick={apply}>
            Load range
          </button>
          {dirty && (
            <button type="button" className="pw-geo-btn" onClick={() => setPending({})}>
              Discard
            </button>
          )}
        </div>
        <button type="button" className="pw-geo-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
          Filters{active ? <span className="pw-geo-count">{active}</span> : null}
        </button>
      </div>
      {open && (
        <div className="pw-geo-filter-popover" role="region" aria-label="Advanced filters">
          <div className="pw-geo-row pw-geo-filter-heading">
            <strong>Filters</strong>
            <span className="pw-geo-grow" />
            <button type="button" className="pw-geo-btn" onClick={() => setOpen(false)}>
              Close filters
            </button>
          </div>
          <div className="pw-geo-filters">
            <div>
              <span className="pw-geo-label">Arrival time</span>
              <div className="pw-geo-row">
                <select
                  aria-label="Arrival time"
                  value={arrival}
                  onChange={(e) => {
                    const v = e.target.value;
                    set(
                      v === "any"
                        ? { hourFrom: null, hourTo: null }
                        : v === "night"
                          ? { hourFrom: 22, hourTo: 7 }
                          : { hourFrom: scope.hourFrom ?? 0, hourTo: scope.hourTo ?? 24 }
                    );
                  }}
                >
                  <option value="any">Any time</option>
                  <option value="night">Night, 22:00 – 07:00</option>
                  <option value="custom">Custom hours</option>
                </select>
                {arrival === "custom" && (
                  <>
                    <select
                      aria-label="Arrivals from"
                      value={scope.hourFrom ?? 0}
                      onChange={(e) => set({ hourFrom: Number(e.target.value) })}
                    >
                      {HOURS.slice(0, 24).map((h) => (
                        <option key={h} value={h}>
                          {pad(h)}
                        </option>
                      ))}
                    </select>
                    <span className="pw-geo-muted">–</span>
                    <select
                      aria-label="Arrivals to"
                      value={scope.hourTo ?? 24}
                      onChange={(e) => set({ hourTo: Number(e.target.value) })}
                    >
                      {HOURS.slice(1).map((h) => (
                        <option key={h} value={h}>
                          {pad(h)}
                        </option>
                      ))}
                    </select>
                  </>
                )}
              </div>
            </div>
            <div>
              <span className="pw-geo-label">Night type</span>
              <select
                aria-label="Night type"
                className="pw-geo-full"
                value={scope.night}
                onChange={(e) => set({ night: e.target.value as NightLabel, overnightOnly: false, lateOnly: false })}
              >
                {NIGHT_LABELS.map(([value, text, rule]) => (
                  <option key={value} value={value} title={rule}>
                    {value ? text : "Any"}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <span className="pw-geo-label">Location</span>
              <div className="pw-geo-seg" role="group" aria-label="Home or away">
                {(
                  [
                    ["any", "Any"],
                    ["exclude", "Away"],
                    ["only", "Home"],
                    ["unknown", "Unknown"],
                  ] as const
                ).map(([v, text]) => (
                  <button type="button" key={v} aria-pressed={scope.home === v} onClick={() => set({ home: v })}>
                    {text}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <span className="pw-geo-label">Length of stay, minutes</span>
              <div className="pw-geo-row">
                <input
                  type="number"
                  min={0}
                  placeholder="Min"
                  aria-label="Minimum minutes"
                  value={scope.minMin ?? ""}
                  onChange={(e) => set({ minMin: e.target.value === "" ? null : Number(e.target.value) })}
                />
                <span className="pw-geo-muted">–</span>
                <input
                  type="number"
                  min={0}
                  placeholder="Max"
                  aria-label="Maximum minutes"
                  value={scope.maxMin ?? ""}
                  onChange={(e) => set({ maxMin: e.target.value === "" ? null : Number(e.target.value) })}
                />
              </div>
            </div>
            <div>
              <span className="pw-geo-label">Places</span>
              <PlaceSearch
                choices={choices}
                onPick={(p) =>
                  set({ locKeys: scope.locKeys.includes(p.loc_key) ? scope.locKeys : [...scope.locKeys, p.loc_key] })
                }
              />
            </div>
            <div>
              <span className="pw-geo-label">Within radius</span>
              {scope.near ? (
                <span className="pw-geo-pill">
                  Within{" "}
                  <input
                    type="number"
                    min={0.05}
                    step={0.05}
                    value={scope.near.miles}
                    aria-label="Miles"
                    onChange={(e) =>
                      scope.near &&
                      set({ near: { ...scope.near, miles: Math.max(0.05, Number(e.target.value) || 0.5) } })
                    }
                  />{" "}
                  mi of {scope.near.label}
                  <button type="button" aria-label="Clear radius" onClick={() => set({ near: null })}>
                    ×
                  </button>
                </span>
              ) : (
                <div className="pw-geo-row">
                  <input
                    type="number"
                    min={0.05}
                    step={0.05}
                    value={miles}
                    aria-label="Miles"
                    onChange={(e) => setMiles(Math.max(0.05, Number(e.target.value) || 0.5))}
                  />
                  <span className="pw-geo-muted">mi of</span>
                  <AddressSearch
                    choices={choices}
                    onPick={(lat, lng, text) => set({ near: { lat, lng, miles, label: text } })}
                  />
                  <select
                    aria-label="Home base as the radius centre"
                    value=""
                    onChange={(e) => {
                      const h = homes.find((x) => x.id === e.target.value);
                      const p = h && homePoint(h);
                      if (h && p) set({ near: { lat: p[1], lng: p[0], miles, label: h.address } });
                    }}
                  >
                    <option value="">Home base</option>
                    {homes.map((h) => (
                      <option key={h.id} value={h.id}>
                        {h.address} ({h.start_date} – {h.end_date ?? "now"})
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
            <div>
              <span className="pw-geo-label">Weekdays</span>
              <div className="pw-geo-checks">
                {WEEKDAYS.map((d) => (
                  <label key={d} className="pw-geo-check">
                    <input
                      type="checkbox"
                      checked={scope.weekdays.includes(d)}
                      onChange={() => set({ weekdays: toggle(scope.weekdays, d) })}
                    />
                    {d.slice(0, 3)}
                  </label>
                ))}
              </div>
            </div>
            <div>
              <span className="pw-geo-label">Google visit type</span>
              <div className="pw-geo-checks">
                {VISIT_TYPES.map((t) => (
                  <label key={t} className="pw-geo-check">
                    <input
                      type="checkbox"
                      checked={scope.types.includes(t)}
                      onChange={() => set({ types: toggle(scope.types, t) })}
                    />
                    {t.replaceAll("_", " ").toLowerCase()}
                  </label>
                ))}
              </div>
            </div>
            <div className="pw-geo-filters-end">
              <button
                type="button"
                className="pw-geo-btn pw-geo-quiet"
                disabled={!active}
                onClick={() => set(NO_FILTERS)}
              >
                Clear filters in draft
              </button>
            </div>
          </div>
          <div className="pw-geo-row pw-geo-filter-footer">
            <span className="pw-geo-muted">{dirty ? "Unapplied changes" : "No pending changes"}</span>
            <span className="pw-geo-grow" />
            <button type="button" className="pw-geo-btn" disabled={!dirty} onClick={() => setPending({})}>
              Discard changes
            </button>
            <button
              type="button"
              className="pw-geo-btn pw-geo-primary"
              disabled={!dirty || !!validation}
              onClick={() => {
                apply();
                if (!validation) setOpen(false);
              }}
            >
              Apply
            </button>
          </div>
        </div>
      )}
      {validation ? (
        <p className="pw-geo-error" role="alert">
          {validation}
        </p>
      ) : null}
      {dirty ? (
        <p className="pw-geo-draft" role="status">
          Choose Load range to apply the pending dates and filters.
        </p>
      ) : null}
      <div className={"pw-geo-row pw-geo-applied" + (dirty ? " is-draft" : "")}>
        {dirty && pills.length ? <strong>Draft filters:</strong> : null}
        {pills.map(([text, undo]) => (
          <span className="pw-geo-pill" key={JSON.stringify(undo)}>
            <span>{text}</span>
            <button type="button" aria-label={`Remove filter: ${text}`} onClick={() => set(undo)}>
              ×
            </button>
          </span>
        ))}
        <strong>
          {fetching ? "Loading" : c ? "Loaded" : "Range"} {usDate(applied.start)} – {usDate(applied.end)}
        </strong>
        <span className="pw-geo-muted" role="status">
          {fetching
            ? "Reading…"
            : c
              ? `${count(c.total_visits, "visit")} · ${count(c.places, "place")} · ${count(c.days_with_visits, "day")} · ${c.total_time_hm.replace(/^\d+/, (n) => Number(n).toLocaleString())} · ${count(c.overnights, "overnight")} · ${count(c.late_nights, "late night")}${c.truncated ? " · partial results" : ""}`
              : ""}
        </span>
      </div>
      {c && onFocusMonth && (
        <LoadedStrip
          key={applied.start + "/" + applied.end}
          start={applied.start}
          end={applied.end}
          days={c.days ?? []}
          focus={focus}
          pick={onFocusMonth}
        />
      )}
    </section>
  );
}
