/** Geo Data Reports view: the report catalogue (31 reports in seven groups, from vestigia/docs/design/2026-11-11-reports-and-
 * analysis.md) as a compact searchable list, one short form for the picked report (name, description, date range, format,
 * Court presentation switch) with its options folded into rows that open one at a time (Sections, Include, Thresholds, Layout,
 * Court options), Generate, and the Generated reports table.
 * Report generation is not built: Generate is disabled and says so; nothing here is saved or sent anywhere (owner 2026-11-11
 * 23:48: dense, not the mockup's layout; tracked in modules/Consignatio/docs/URGENT-TODO.md).
 * Inputs: the applied date range (the form's default). Output: the view. Effects: none.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12.
 */
import { useMemo, useState, type ReactNode } from "react";
import type { ScopeState } from "./geo-scope";

type Report = [name: string, description: string, sections: string[]];
const CATALOGUE: Array<[string, Report[]]> = [
  ["Time", [
    ["Daily rundown", "One day in time order: where she woke, each trip, arrival and stay, and where she slept.", ["Narrative of the day", "Map of the day", "Visits and trips", "Hidden stops", "Second-device signals"]],
    ["Daily book", "A daily rundown for every day in the range, one section per day with bookmarks.", ["Narrative per day", "Map per day", "Visits and trips", "Hidden stops"]],
    ["Weekly summary", "One line per day: nights home or away, late nights, new places, longest trip.", ["Week table", "Compared with her usual week", "Top places", "New places"]],
    ["Monthly summary", "Monthly totals, top places, routine changes, places new and gone that month.", ["Monthly totals", "Top places", "Routine changes", "Places new and gone"]],
    ["Period comparison", "Two date ranges side by side with the differences highlighted.", ["Measures side by side", "Places only in one period", "Charts"]]]],
  ["Place", [
    ["Place dossier", "One address: every visit, its weekday and hour pattern, where she came from and went next.", ["Every visit", "Weekday and hour pattern", "Before and after", "Overnights there", "Map"]],
    ["Proximity report", "Every recorded point within a distance of an address, grouped by day.", ["Days near the address", "First and last time each day", "Visits, points, paths and trips", "Map"]],
    ["Homes and nights", "Each home period: nights at home, nights away and where.", ["Home periods", "Nights at home", "Nights away and where"]]]],
  ["Behaviour", [
    ["Overnights and late nights", "Every night away and every late night, with place, arrival and departure.", ["Nights away", "Late nights", "Places by count"]],
    ["Routine", "Her most regular places and weekly rhythm, and when a routine starts or stops.", ["Regular places", "Weekly rhythm", "Starts and stops"]],
    ["Unusual days", "Days that differ most from her usual pattern for that weekday, ranked.", ["Ranked days", "Why each day stands out", "Links to daily rundowns"]],
    ["Trips and routes", "Most frequent routes, trips at unusual hours, longest trips.", ["Frequent routes", "Unusual hours", "Longest trips"]],
    ["Behaviour measures", "Range of movement, predictability, day types, anchor places and unusual transitions.", ["Radius of gyration", "Predictability", "Day types", "Home and anchor places", "Unusual transitions"]]]],
  ["Gaps and hidden stops", [
    ["Gap anchors", "Each gap in the record with the last place before it and the first place after.", ["Gaps with both anchors", "Distance between anchors", "Overnight gaps"]],
    ["Night silences", "Gaps that begin between 22:00 and 07:00 or cover most of a night.", ["Night gaps", "Place before and after", "Home or away"]],
    ["Silences unusual for her", "Gaps at an hour or weekday when she normally records.", ["Her usual recording pattern", "Gaps outside it"]],
    ["Could she have got there?", "For each gap that ends somewhere else: drive time against the length of the gap.", ["Gap and drive time", "Time left over"]],
    ["Hidden stops", "Trips and stretches that took longer than expected, with the unrecorded time inside them.", ["Stops inside trips", "Slow trips", "Slow steps and legs", "Map"]],
    ["Second device", "Signals that two devices recorded to this timeline.", ["Points away from a visit", "Jumps and flips", "Twin fixes", "Days ranked"]]]],
  ["Data quality", [
    ["Coverage", "Per day: hours with data, the longest silence, number of GPS points, days with none.", ["Calendar of coverage", "Empty days", "Longest silences"]],
    ["Source data quality", "Google’s own confidence scores for visits, places and activity types.", ["Visit probability", "Place probability", "Activity-type probability"]],
    ["Movement plausibility", "Impossible speeds, teleports, and trips whose distance disagrees with their ends.", ["Impossible speeds", "Teleports", "Distance mismatches"]],
    ["Internal consistency", "Records that contradict each other: visits against places, activities against visits.", ["Visit and place far apart", "Activity ends against visits", "Paths against activities"]],
    ["Geocode accuracy", "How closely Radar and Google agree on each place, for the range.", ["Within variance", "Disagreements", "Unanswered"]],
    ["Noise and duplicates", "GPS drift, exact copies and twin fixes, and how much each changes the totals.", ["Noise by reason", "Duplicates", "Twins", "Effect on totals"]]]],
  ["Court", [
    ["Exhibit packet", "One PDF per exhibit set: case caption cover, exhibit index, numbered and stamped exhibits.", ["Cover", "Exhibit index", "Exhibits", "Method and source appendix"]],
    ["Plain-language summary", "One page per exhibit: what it shows and what it does not.", ["Summary per exhibit", "Limits beside each claim"]],
    ["Timeline exhibit", "A chronology of chosen days or events, one page each, with map thumbnails.", ["Chosen days", "Map thumbnails"]],
    ["Slides", "The same exhibits as a slide deck.", ["One exhibit per slide"]],
    ["Presentation mode", "Full screen, large type, one point per screen, stepped with the arrow keys.", ["Day replay", "Place calendar", "Charts"]]]],
  ["Data", [
    ["Full data package", "Every table for the range with a manifest of counts and checksums, zipped.", ["Visits", "Activities", "Paths", "GPS points", "Manifest"]]]],
];
const INCLUDE: Array<[string, boolean]> = [["Method and source appendix", true], ["Data-quality summary", true], ["Geocode-variance summary", false], ["Limits of the data", true],
  ["Maps", true], ["Charts", true], ["Attached data files", false], ["Flagged items only", false]];
const COURT: Array<[string, boolean]> = [["Cover with case caption", true], ["Exhibit index", true], ["Exhibit stamp on every page", true], ["Source cited for every figure", true],
  ["Source file metadata and checksum", true], ["Provider call dates (Radar, Google)", true], ["Plain-language summary per exhibit", true],
  ["Recorded fact and inference marked separately", true], ["Competing explanations for key claims", false], ["Timeline exhibit, one day per page", false], ["Slides", false], ["Presentation mode, full screen", false]];
type Fold = "sections" | "include" | "thresholds" | "layout" | "court";

/** A row that opens its options; only one is open at a time. */
function FoldRow({ id, open, setOpen, label, children }: { id: Fold; open: Fold | null; setOpen: (f: Fold | null) => void; label: string; children: ReactNode }) {
  const isOpen = open === id;
  return <div className="pw-geo-fold">
    <button type="button" className="pw-geo-fold-head" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : id)}><span aria-hidden="true">{isOpen ? "▾" : "▸"}</span>{label}</button>
    {isOpen ? <div className="pw-geo-fold-body">{children}</div> : null}
  </div>;
}
/** A tight grid of checkboxes over a name → ticked map. */
function Ticks({ names, ticked, onToggle }: { names: string[]; ticked: Record<string, boolean>; onToggle: (name: string) => void }) {
  return <div className="pw-geo-tickgrid">{names.map(n => <label key={n} className="pw-geo-check"><input type="checkbox" checked={!!ticked[n]} onChange={() => onToggle(n)} />{n}</label>)}</div>;
}

/** The Reports view. */
export function GeoReports({ scope }: { scope: ScopeState }) {
  const [q, setQ] = useState("");
  const [name, setName] = useState(CATALOGUE[0][1][0][0]);
  const report = CATALOGUE.flatMap(([, r]) => r).find(r => r[0] === name) ?? CATALOGUE[0][1][0];
  const [from, setFrom] = useState(scope.start), [to, setTo] = useState(scope.end);
  const [format, setFormat] = useState("pdf");
  const [court, setCourt] = useState(false);
  const [open, setOpen] = useState<Fold | null>(null);
  const [off, setOff] = useState<Record<string, boolean>>({}); // sections switched off, by "report|section"
  const [include, setInclude] = useState<Record<string, boolean>>(() => Object.fromEntries(INCLUDE));
  const [courtTicks, setCourtTicks] = useState<Record<string, boolean>>(() => Object.fromEntries(COURT));
  const [layout, setLayout] = useState({ orientation: "portrait", numbers: true, cover: true, output: "one", label: "context" });
  const [limits, setLimits] = useState({ ratio: "1.5", variance: 30, noise: 150, gap: 12 });
  const [caption, setCaption] = useState(""), [numbering, setNumbering] = useState("letters"), [firstExhibit, setFirstExhibit] = useState("A");
  const needle = q.trim().toLowerCase();
  const shown = useMemo(() => CATALOGUE.map(([g, items]) => [g, items.filter(r => !needle || r[0].toLowerCase().includes(needle) || r[1].toLowerCase().includes(needle))] as [string, Report[]]).filter(([, items]) => items.length), [needle]);
  const sections = Object.fromEntries(report[2].map(s => [s, !off[`${report[0]}|${s}`]]));
  const flip = (set: (f: (prev: Record<string, boolean>) => Record<string, boolean>) => void) => (n: string) => set(prev => ({ ...prev, [n]: !prev[n] }));
  const pickCourt = (on: boolean) => { setCourt(on); setLayout(l => ({ ...l, label: on ? "exhibit" : "context" })); if (!on && open === "court") setOpen(null); };
  return <div className="pw-geo-reports">
    <div className="pw-geo-rlist">
      <input type="search" placeholder="Search reports" aria-label="Search reports" value={q} onChange={e => setQ(e.target.value)} />
      <div className="pw-geo-rlist-items">{shown.map(([group, items]) => <div key={group} role="group" aria-label={group}>
        <h4>{group}</h4>{items.map(r => <button type="button" key={r[0]} title={r[1]} aria-pressed={r[0] === name} onClick={() => setName(r[0])}>{r[0]}</button>)}</div>)}</div>
    </div>
    <div className="pw-geo-rform">
      <div className="pw-geo-row"><h3>{report[0]}</h3><span className="pw-geo-grow" />
        <button type="button" role="switch" aria-checked={court} className="pw-geo-switch" onClick={() => pickCourt(!court)}><i aria-hidden="true" />Court presentation</button></div>
      <p className="pw-geo-muted pw-geo-rdesc">{report[1]}</p>
      <div className="pw-geo-row">
        <span className="pw-geo-label">Dates</span>
        <input type="date" aria-label="Report from" value={from} onChange={e => setFrom(e.target.value)} /><span className="pw-geo-muted">–</span>
        <input type="date" aria-label="Report to" value={to} onChange={e => setTo(e.target.value)} />
        {(from !== scope.start || to !== scope.end) ? <button type="button" className="pw-geo-btn pw-geo-quiet" onClick={() => { setFrom(scope.start); setTo(scope.end); }}>Use applied range</button> : null}
        <span className="pw-geo-divider" aria-hidden="true" />
        <span className="pw-geo-label">Format</span>
        <select aria-label="Format" value={format} onChange={e => setFormat(e.target.value)}><option value="pdf">PDF</option><option value="md">Markdown</option><option value="docx">Word</option></select>
      </div>
      <div className="pw-geo-folds">
        <FoldRow id="sections" open={open} setOpen={setOpen} label={`Sections · ${Object.values(sections).filter(Boolean).length}`}>
          <Ticks names={report[2]} ticked={sections} onToggle={s => setOff(prev => ({ ...prev, [`${report[0]}|${s}`]: !prev[`${report[0]}|${s}`] }))} /></FoldRow>
        <FoldRow id="include" open={open} setOpen={setOpen} label={`Include · ${Object.values(include).filter(Boolean).length}`}>
          <Ticks names={INCLUDE.map(i => i[0])} ticked={include} onToggle={flip(setInclude)} /></FoldRow>
        <FoldRow id="thresholds" open={open} setOpen={setOpen} label="Thresholds">
          <div className="pw-geo-tickgrid">
            <label className="pw-geo-check">Expected time <select value={limits.ratio} onChange={e => setLimits({ ...limits, ratio: e.target.value })}>{["1.25", "1.5", "2", "3"].map(r => <option key={r} value={r}>{Math.round(Number(r) * 100)}%</option>)}</select></label>
            <label className="pw-geo-check">Geocode variance <input type="number" value={limits.variance} onChange={e => setLimits({ ...limits, variance: Number(e.target.value) })} /> m</label>
            <label className="pw-geo-check">Noise radius <input type="number" value={limits.noise} onChange={e => setLimits({ ...limits, noise: Number(e.target.value) })} /> m</label>
            <label className="pw-geo-check">Minimum gap <input type="number" value={limits.gap} onChange={e => setLimits({ ...limits, gap: Number(e.target.value) })} /> h</label>
          </div></FoldRow>
        <FoldRow id="layout" open={open} setOpen={setOpen} label="Layout">
          <div className="pw-geo-tickgrid">
            <div className="pw-geo-seg" role="group" aria-label="Orientation">{[["portrait", "Portrait"], ["landscape", "Landscape"]].map(([v, t]) => <button type="button" key={v} aria-pressed={layout.orientation === v} onClick={() => setLayout({ ...layout, orientation: v })}>{t}</button>)}</div>
            <div className="pw-geo-seg" role="group" aria-label="Output">{[["one", "One file"], ["day", "One per day"], ["both", "Both"]].map(([v, t]) => <button type="button" key={v} aria-pressed={layout.output === v} onClick={() => setLayout({ ...layout, output: v })}>{t}</button>)}</div>
            <select aria-label="Page label" value={layout.label} onChange={e => setLayout({ ...layout, label: e.target.value })}><option value="context">Context analysis — not evidence</option><option value="exhibit">Exhibit label</option><option value="none">No page label</option></select>
            <label className="pw-geo-check"><input type="checkbox" checked={layout.numbers} onChange={() => setLayout({ ...layout, numbers: !layout.numbers })} />Page numbers</label>
            <label className="pw-geo-check"><input type="checkbox" checked={layout.cover} onChange={() => setLayout({ ...layout, cover: !layout.cover })} />Cover page</label>
          </div></FoldRow>
        {court ? <FoldRow id="court" open={open} setOpen={setOpen} label={`Court options · ${Object.values(courtTicks).filter(Boolean).length}`}>
          <div className="pw-geo-tickgrid">
            <input type="text" aria-label="Case caption" placeholder="Case caption" value={caption} onChange={e => setCaption(e.target.value)} />
            <div className="pw-geo-row"><div className="pw-geo-seg" role="group" aria-label="Exhibit numbering">{[["letters", "A, B, C"], ["numbers", "1, 2, 3"]].map(([v, t]) => <button type="button" key={v} aria-pressed={numbering === v} onClick={() => setNumbering(v)}>{t}</button>)}</div>
              <input type="text" className="pw-geo-short" aria-label="First exhibit" value={firstExhibit} onChange={e => setFirstExhibit(e.target.value)} /></div>
          </div>
          <Ticks names={COURT.map(c => c[0])} ticked={courtTicks} onToggle={flip(setCourtTicks)} /></FoldRow> : null}
      </div>
      <div className="pw-geo-row"><button type="button" className="pw-geo-btn pw-geo-primary" disabled>Generate</button><span className="pw-geo-muted">Report generation is not built yet</span></div>
    </div>
    <div className="pw-geo-generated">
      <h3>Generated reports</h3>
      <table className="pw-geo-table"><thead><tr><th>Report</th><th>Type</th><th>Date range</th><th>Created</th><th>Format</th></tr></thead>
        <tbody><tr className="pw-geo-empty-row"><td colSpan={5}>No reports generated</td></tr></tbody></table>
    </div>
  </div>;
}
