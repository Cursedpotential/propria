import { formatTimeBound, type ItemTime, type TimelineAxis } from "@/lib/analysis-timeline";
import { formatDate, WORKBENCH_TIME_ZONE } from "@/lib/utils";

type EpochUnit = "seconds" | "milliseconds";
type GraphTime = { epochMs: number | null; calendar: string | null; label: string };
const calendar = new Intl.DateTimeFormat("en-US", {
  timeZone: WORKBENCH_TIME_ZONE, year: "numeric", month: "2-digit", day: "2-digit",
});

// A calendar day is not an instant. Project an instant into the same Eastern
// calendar as Timeline before comparing a day cutoff, including on DST changes.
function easternDay(epochMs: number) {
  const parts = calendar.formatToParts(epochMs);
  const part = (name: string) => parts.find((p) => p.type === name)!.value;
  return [part("year").padStart(4, "0"), part("month"), part("day")].join("-");
}

function unresolved(label: string): GraphTime {
  return { epochMs: null, calendar: null, label };
}

function validCalendar(value: string) {
  const [year, month = 1, day = 1] = value.split("-").map(Number);
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  return year > 0 && day > 0 && day <= [0, 31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month];
}

// Source adapters must declare a numeric unit. Never guess from digit count,
// parse an unzoned wall clock as browser-local, or assign midnight to a year.
export function graphTime(value: unknown, unit?: EpochUnit): GraphTime {
  if (value == null || value === "") return unresolved("Time unavailable");
  const text = typeof value === "string" ? value.trim() : "";
  let epochMs: number;
  const numeric = /^-?\d+(?:\.\d+)?$/.test(text) && (unit !== undefined || !/^\d{4}$/.test(text));
  if (typeof value === "number" || numeric) {
    if (!unit) return unresolved("Epoch unit unknown");
    epochMs = Math.floor(Number(value) * (unit === "seconds" ? 1000 : 1));
  } else {
    if (/^\d{4}(?:-\d{2}(?:-\d{2})?)?$/.test(text) && validCalendar(text)) {
      return { epochMs: null, calendar: text, label: text };
    }
    const match = /^(\d{4}-\d{2}-\d{2})[T ]([01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$/i.exec(text);
    if (!match || !validCalendar(match[1])) return unresolved("Time unavailable");
    if (!match[3]) return unresolved("Time zone unknown");
    epochMs = Date.parse(text.replace(" ", "T"));
  }
  if (!Number.isFinite(epochMs) || Math.abs(epochMs) > 8.64e15) return unresolved("Time unavailable");
  return { epochMs, calendar: easternDay(epochMs), label: formatDate(epochMs) };
}

export function graphAxisTime(time: ItemTime, axis: TimelineAxis): GraphTime {
  if (axis === "said") return graphTime(time.said_at);
  if (axis === "discovered") return graphTime(time.discovered_at);
  const bound = time.occurred;
  const start = time.occurred_start ?? bound?.start;
  if (!bound || !bound.precision || bound.precision === "exact") return graphTime(start);
  // Coarse bounds can have database timestamps for indexing. Respect the
  // original precision even if that lower bound looks like an exact timestamp.
  const label = formatTimeBound(bound);
  const width = bound.precision === "year" ? 4 : bound.precision === "month" ? 7 : bound.precision === "day" ? 10 : 0;
  if (width && start) {
    const calendar = graphTime(start.slice(0, width));
    return { ...calendar, label: formatTimeBound({ ...bound, start }) };
  }
  if (bound.precision === "range") {
    const first = graphTime(start);
    const last = graphTime(time.occurred_end ?? bound.end);
    const words = bound.stated_words ? " (“" + bound.stated_words + "”)" : "";
    return { ...first, label: first.label + " – " + last.label + words };
  }
  return unresolved(label);
}

// Compare exact instants numerically even during the repeated fall-back hour.
// Coarse calendar keys group partial dates without assigning a fake instant.
export function compareGraphTimes(a: GraphTime, b: GraphTime) {
  if (a.epochMs != null && b.epochMs != null) return a.epochMs - b.epochMs;
  if (a.calendar == null || b.calendar == null) return Number(a.calendar == null) - Number(b.calendar == null);
  if (a.calendar !== b.calendar) return a.calendar < b.calendar ? -1 : 1;
  return Number(a.epochMs != null) - Number(b.epochMs != null);
}
