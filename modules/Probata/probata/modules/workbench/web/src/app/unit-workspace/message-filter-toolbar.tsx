import { useRef, useState, type ButtonHTMLAttributes } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "@tanstack/react-form";
import { messageWorkspaceData, type MessageFacetResponse } from "@/lib/message-workspace-data";
import { EMPTY_FILTER, parseSearchMode, type Filter } from "./message-workspace-model";
import {
  availableDimensions,
  DIMENSION_LABELS,
  facetChips,
  selectedFacetLabel,
  type FilterDimension,
} from "./message-filter-model";
import "./message-filter-toolbar.css";

function Control(props: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} type={props.type ?? "button"} className={`mw-control ${props.className ?? ""}`} />;
}

export function FilterToolbar({
  initial,
  onApply,
  showPlatform,
  table,
  address,
  jump,
  jumping,
}: {
  initial: Filter;
  onApply: (value: Filter) => void;
  showPlatform: boolean;
  table?: string;
  address?: string;
  jump: (day: string, time: string) => void;
  jumping: boolean;
}) {
  const form = useForm({ defaultValues: initial, onSubmit: ({ value }) => onApply(value) });
  const queryClient = useQueryClient();
  const [dimension, setDimension] = useState<FilterDimension | "">("");
  const [search, setSearch] = useState("");
  const [jumpValue, setJumpValue] = useState("");
  const committedJump = useRef("");
  function commitJump(value: string) {
    if (value === committedJump.current || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return;
    const [day, time] = value.split("T");
    committedJump.current = value;
    jump(day, time);
  }
  const dimensions = availableDimensions(showPlatform);
  const activeDimension = dimension && dimensions.includes(dimension) ? dimension : "";
  const facetKey = (selected: FilterDimension | "") =>
    ["message-workspace-facets", table, address || "", selected] as const;
  const facets = useQuery({
    queryKey: [...facetKey(activeDimension), search],
    queryFn: ({ signal }) =>
      messageWorkspaceData.listFacets(
        { table: table!, address, dimension: activeDimension as FilterDimension, q: search },
        signal
      ),
    enabled: !!table && !!activeDimension,
    staleTime: 120_000,
    gcTime: 600_000,
    refetchOnWindowFocus: false,
    retry: false,
  });
  function applyDimension(selected: FilterDimension, value: string) {
    form.setFieldValue(selected, value);
    onApply({ ...form.state.values, [selected]: value });
  }
  function label(selected: FilterDimension, value: string) {
    const cached = queryClient
      .getQueriesData<MessageFacetResponse>({ queryKey: facetKey(selected) })
      .flatMap(([, response]) => response?.items ?? []);
    return selectedFacetLabel(selected, value, cached);
  }
  const options = facets.data?.items ?? [];
  return (
    <form
      className="mw-bar mw-filters mw-facet-toolbar"
      onSubmit={(event) => {
        event.preventDefault();
        void form.handleSubmit();
      }}
    >
      <form.Field name="q">
        {(field) => (
          <input
            aria-label="Search messages"
            placeholder="Search messages"
            className="mw-control mw-grow"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <select
        className="mw-control mw-facet-dimension"
        aria-label="Filter by"
        value={activeDimension}
        onChange={(event) => {
          const value = event.target.value;
          setDimension(dimensions.find((item) => item === value) ?? "");
          setSearch("");
        }}
      >
        <option value="">Filter by</option>
        {dimensions.map((item) => (
          <option key={item} value={item}>
            {DIMENSION_LABELS[item]}
          </option>
        ))}
      </select>
      <select
        className="mw-control mw-facet-value"
        aria-label="Filter value"
        value={activeDimension ? initial[activeDimension] : ""}
        disabled={!activeDimension || !table || facets.isPending || facets.isError}
        onChange={(event) => {
          if (activeDimension) applyDimension(activeDimension, event.target.value);
        }}
      >
        <option value="">
          {activeDimension
            ? facets.isPending
              ? "Loading values..."
              : facets.isError
                ? "Values unavailable"
                : `Choose ${DIMENSION_LABELS[activeDimension].toLowerCase()}`
            : "Choose value"}
        </option>
        {activeDimension &&
          initial[activeDimension] &&
          !options.some((item) => item.value === initial[activeDimension]) && (
            <option value={initial[activeDimension]}>{label(activeDimension, initial[activeDimension])}</option>
          )}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {activeDimension ? selectedFacetLabel(activeDimension, option.value, options) : option.label}
          </option>
        ))}
      </select>
      {!!activeDimension && (facets.data?.has_more || search) && (
        <input
          className="mw-control mw-facet-search"
          aria-label="Search filter values"
          placeholder="Find value"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      )}
      {facets.isError && !!activeDimension && (
        <Control title={facets.error.message} onClick={() => void facets.refetch()}>
          Retry values
        </Control>
      )}
      <div className="mw-filter-chips" aria-label="Applied filters">
        {facetChips(initial, showPlatform).map(({ dimension: applied, value }) => (
          <Control
            key={applied}
            className="mw-filter-chip"
            aria-label={`Remove ${DIMENSION_LABELS[applied]} filter`}
            onClick={() => applyDimension(applied, "")}
          >
            {DIMENSION_LABELS[applied]}: {label(applied, value)} <span aria-hidden="true">x</span>
          </Control>
        ))}
        {!!initial.direction && (
          <Control
            className="mw-filter-chip"
            aria-label="Remove direction filter"
            onClick={() => onApply({ ...form.state.values, direction: "" })}
          >
            {initial.direction === "sent" ? "Outgoing" : "Incoming"} <span aria-hidden="true">x</span>
          </Control>
        )}
        {!!(initial.from || initial.to) && (
          <Control
            className="mw-filter-chip"
            aria-label="Remove existing date range"
            onClick={() => onApply({ ...form.state.values, from: "", to: "" })}
          >
            Date range <span aria-hidden="true">x</span>
          </Control>
        )}
      </div>
      <details className="mw-pop">
        <summary className="mw-control">Advanced filters</summary>
        <div className="mw-pop-panel">
          <form.Field name="mode">
            {(field) => (
              <label>
                Search mode{" "}
                <select
                  className="mw-control"
                  value={field.state.value}
                  onChange={(event) => {
                    const mode = parseSearchMode(event.target.value);
                    field.handleChange(mode);
                    if (mode !== "standard") form.setFieldValue("order", "chronological");
                  }}
                >
                  <option value="standard">Full-text</option>
                  <option value="literal">Literal (exact substring)</option>
                  <option value="fuzzy">Fuzzy (one edit per word)</option>
                </select>
              </label>
            )}
          </form.Field>
          <form.Subscribe selector={(state) => state.values.mode === "standard" && !!state.values.q.trim()}>
            {(canRank) => (
              <form.Field name="order">
                {(field) => (
                  <label>
                    Result order
                    <select
                      className="mw-control"
                      value={field.state.value}
                      onChange={(event) =>
                        field.handleChange(event.target.value === "relevance" ? "relevance" : "chronological")
                      }
                    >
                      <option value="chronological">Chronological</option>
                      <option value="relevance" disabled={!canRank}>
                        BM25 relevance
                      </option>
                    </select>
                  </label>
                )}
              </form.Field>
            )}
          </form.Subscribe>
          <form.Field name="direction">
            {(field) => (
              <label>
                Direction{" "}
                <select
                  className="mw-control"
                  value={field.state.value}
                  onChange={(event) => field.handleChange(event.target.value)}
                >
                  <option value="">All</option>
                  <option value="received">Incoming</option>
                  <option value="sent">Outgoing</option>
                </select>
              </label>
            )}
          </form.Field>
          <p>
            Full-text uses BM25 when indexed; literal is an exact substring. Fuzzy allows one insertion, deletion,
            substitution or adjacent swap in each word of three or more characters. ASCII single words use ASCII edits;
            phrases and other terms use Unicode word matching. Jump to date/time uses chronological order.
          </p>
        </div>
      </details>
      <label className="mw-date-jump" title="Eastern date/time. Press Enter or leave the field to jump. Repeated fall-back times use the first occurrence.">
        <span>{jumping ? "Finding…" : "Jump to (ET)"}</span>
        <input
          type="datetime-local"
          aria-label="Jump to date/time (Eastern)"
          className="mw-control"
          value={jumpValue}
          onChange={(event) => {
            setJumpValue(event.target.value);
            committedJump.current = "";
          }}
          onBlur={(event) => commitJump(event.currentTarget.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              committedJump.current = "";
              commitJump(event.currentTarget.value);
            }
          }}
        />
      </label>
      <Control type="submit">Apply</Control>
      <Control
        onClick={() => {
          form.reset(EMPTY_FILTER);
          onApply(EMPTY_FILTER);
        }}
      >
        Reset
      </Control>
    </form>
  );
}
