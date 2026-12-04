/**
 * Verified location editor, separate from original Recorded values and all provider claims.
 * Inputs: one source-bound actual record, optional explicitly selected records, and an onSaved(registryRevision) callback.
 * Output: recorded/current verified values, owner-place selection or draft creation, exact-target preview and history.
 * Effects: reads verified-places and record verification; preview/undo-preview are read-only. Only Confirm save/undo posts
 * the exact preview command to commit. Draft owner-place creation and assignment are atomic on that commit.
 * Contract: server/geo/verified.py and db/graph/026_verified_locations.surql, coordinated with geo_data 2026-11-13.
 * Visits/points use role location; activities require an explicit start/end. Paths require explicit real point targets.
 * No nearest-neighbour propagation, provider overwrite, operator inference, or automatic commit occurs here.
 */
import { useState } from "react";
import type { GeoCorrectionNotice } from "@/lib/geo-client";
import { useMutation, useQuery } from "@tanstack/react-query";
import { GeoApiError, geoErrorText } from "@/lib/geo-client";
import "./geo-verified-location.css";

type Kind = "visit" | "activity" | "point";
type Role = "location" | "start" | "end";
type Point = [number, number];
type Fields = Record<string, unknown>;
export interface GeoVerifiedRecord {
  sha: string;
  kind: Kind | "path";
  id: string;
  role?: string;
}
/** Actual source visit offered by the parent as an optional, explicitly chosen recorded destination. */
export interface GeoVerifiedOriginOption {
  sha: string;
  kind: "visit";
  id: string;
  label?: string;
  address?: string;
  point?: Point;
  start_et?: string;
}
interface RecordedOrigin {
  source_sha: string;
  kind: "visit";
  id: string;
}
interface Target {
  kind: Kind;
  id: string;
  role: Role;
  occurrence_key?: string;
}
interface Place {
  place_id: string;
  place_revision: number;
  label: string;
  address: string | null;
  point: Point;
  provenance: Fields;
  recorded_origins?: RecordedOrigin[];
}
interface Assignment {
  active: boolean;
  assignment_id: string;
  revision: number;
  place_id?: string;
  place_revision?: number;
  label?: string;
  address?: string | null;
  point?: Point;
}
interface Change {
  change_id: string;
  revision: number;
  attribution: { operator: string; method: "operator_supplied" };
  reason: string;
  created_at: string;
  before: unknown;
  after: unknown;
}
interface RecordState {
  target: Target;
  registry_revision: number;
  recorded: { label: string | null; address: string | null; point: Point | null };
  assignment: Assignment | null;
  history: Change[];
}
type PlaceChoice = (
  { place_id: string; place_revision: number } | { label: string; address: string | null; point: Point }
) & { recorded_origin?: RecordedOrigin };
interface Preview {
  preview_hash: string;
  expected_revision: number;
  affected_count: number;
  assignment_count: number;
  targets: Target[];
  place: unknown;
  command: Fields;
  group_preview?: {
    recorded_destination_occurrences: number;
    assignment_occurrences: number;
    combined_occurrences: number;
  };
}
interface Receipt {
  change_id: string;
  revision: number;
  affected_count: number;
  assignment_count: number;
}
interface Props {
  record: GeoVerifiedRecord;
  /** Parent-selected actual records only. Bulk stays off until the operator explicitly chooses this selection. */
  selectedRecords?: GeoVerifiedRecord[];
  /** Actual visits only; none is selected automatically or inferred from the targets, label or nearby coordinates. */
  recordedOriginCandidates?: GeoVerifiedOriginOption[];
  /** Parent updates the global basis revision and invalidates source, analysis and report-preview caches. */
  onSaved: (revision: number, notice?: GeoCorrectionNotice) => void;
  /** True only after an explicit table selection; regular record details still default to one occurrence. */
  explicitSelection?: boolean;
}

/** Call a verified-registry endpoint and preserve a server failure's status/detail instead of fabricating local state. */
async function registryRequest<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/geo${path}`, {
    method: body === undefined ? "GET" : "POST",
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const answer = await response.json();
      detail = typeof answer.detail === "string" ? answer.detail : JSON.stringify(answer.detail ?? answer);
    } catch {
      /* preserve HTTP status */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}
/** Check a supplied WGS84 longitude/latitude without turning absent values into zero. */
function validPoint(value: unknown): value is Point {
  return (
    Array.isArray(value) &&
    value.length === 2 &&
    typeof value[0] === "number" &&
    typeof value[1] === "number" &&
    Number.isFinite(value[0]) &&
    Number.isFinite(value[1]) &&
    Math.abs(value[0]) <= 180 &&
    Math.abs(value[1]) <= 90
  );
}
/** Make geospatial API order readable; all writes continue to use the original [longitude, latitude] order. */
function pointText(value: unknown): string {
  return validPoint(value) ? `lat ${value[1]}, lng ${value[0]}` : "Position not provided";
}
/** Resolve only API-supported record/role combinations; unknown roles and path-wide assignments stay unavailable. */
function targetOf(record: GeoVerifiedRecord, activityRole?: string): Target | null {
  if (!record.id || record.kind === "path") return null;
  const role = record.kind === "activity" ? (activityRole ?? record.role) : (record.role ?? "location");
  if (
    (record.kind === "activity" && role !== "start" && role !== "end") ||
    (record.kind !== "activity" && role !== "location")
  )
    return null;
  return { kind: record.kind, id: record.id, role: role as Role };
}
/** Compact display of returned recorded/verified data without substituting a provider claim for an assignment. */
function LocationValue({
  label,
  address,
  point,
  empty,
}: {
  label?: string | null;
  address?: string | null;
  point?: Point | null;
  empty: string;
}) {
  return (
    <div className="pw-geo-verified-value">
      <strong>{label || address || empty}</strong>
      {address && address !== label ? <span>{address}</span> : null}
      {validPoint(point) ? <span className="pw-geo-verified-coordinates">{pointText(point)}</span> : null}
    </div>
  );
}

/** Key the editor by actual identities, so a new selection cannot inherit another record's draft or preview. */
export function GeoVerifiedLocation(props: Props) {
  const [opened, setOpened] = useState(false);
  const key = JSON.stringify([props.record, props.selectedRecords ?? []]);
  return (
    <details
      className="pw-geo-verified-disclosure"
      onToggle={(event) => {
        if (event.currentTarget.open) setOpened(true);
      }}
    >
      <summary>Verified location · Review or correct</summary>
      {opened ? <VerifiedLocationEditor key={key} {...props} /> : null}
    </details>
  );
}

/** One explicit assignment/undo workflow. Original and provider comparison belongs beside this panel in the parent. */
function VerifiedLocationEditor({
  record,
  selectedRecords = [],
  recordedOriginCandidates = [],
  onSaved,
  explicitSelection = false,
}: Props) {
  const [activityRole, setActivityRole] = useState(record.role ?? "");
  const [bulk, setBulk] = useState(explicitSelection);
  const [mode, setMode] = useState<"existing" | "new">("existing");
  const [search, setSearch] = useState("");
  const [placeId, setPlaceId] = useState("");
  const [originKey, setOriginKey] = useState("");
  const [originSearch, setOriginSearch] = useState("");
  const [label, setLabel] = useState("");
  const [address, setAddress] = useState("");
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [operator, setOperator] = useState("");
  const [reason, setReason] = useState("");
  const [undoId, setUndoId] = useState<string | null>(null);
  const [prepared, setPrepared] = useState<{ fingerprint: string; data: Preview } | null>(null);
  const [validation, setValidation] = useState("");
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const sourcePath = `/sources/${encodeURIComponent(record.sha)}/verified-locations`;
  const individual = targetOf(record, activityRole);
  const selectionError = selectedRecords.some((item) => item.sha !== record.sha)
    ? "Bulk selection must belong to this source."
    : record.kind === "path" && selectedRecords.some((item) => item.kind !== "point")
      ? "A path requires explicitly selected actual point records."
      : selectedRecords.some((item) => !targetOf(item))
        ? "Every selected activity needs an explicit start or end role; unknown roles cannot be assigned."
        : "";
  const selectedTargets = selectedRecords.map((item) => targetOf(item)).filter((item): item is Target => !!item);
  const targets =
    bulk && !selectionError
      ? [
          ...new Map(
            selectedTargets.map((target) => [JSON.stringify([target.kind, target.id, target.role]), target])
          ).values(),
        ]
      : !bulk && individual
        ? [individual]
        : [];
  const anchor = individual ?? (bulk && !selectionError ? targets[0] : undefined);
  const places = useQuery({
    queryKey: ["geo", "verified-places"],
    staleTime: 60_000,
    retry: false,
    queryFn: async ({ signal }) => {
      const answer = await registryRequest<{ places: Place[] }>("/verified-places", undefined, signal);
      if (!answer || !Array.isArray(answer.places))
        throw new Error("Owner-place registry returned an incomplete contract.");
      return answer;
    },
  });
  const state = useQuery({
    queryKey: ["geo", record.sha, "verified-location", anchor],
    enabled: !!record.sha && !!anchor,
    staleTime: 30_000,
    retry: false,
    queryFn: async ({ signal }) => {
      const answer = await registryRequest<RecordState>(`${sourcePath}/record`, anchor, signal);
      if (!answer || typeof answer.registry_revision !== "number" || !answer.target || !Array.isArray(answer.history))
        throw new Error("Record verification returned an incomplete contract.");
      return answer;
    },
  });
  const current = state.data;
  const listedPlaces = places.data?.places ?? [];
  const chosenPlace = listedPlaces.find((place) => place.place_id === placeId);
  const matches = listedPlaces.filter((place) =>
    [place.label, place.address, place.place_id].some((value) => value?.toLowerCase().includes(search.toLowerCase()))
  );
  const originOptions = [
    ...new Map(
      recordedOriginCandidates
        .filter((item) => item.kind === "visit" && !!item.sha && !!item.id)
        .map((item) => [JSON.stringify([item.sha, item.id]), item])
    ).entries(),
  ];
  const visibleOrigins = originOptions.filter(
    ([key, item]) =>
      key === originKey ||
      [item.label, item.address].some((value) => value?.toLowerCase().includes(originSearch.toLowerCase()))
  );
  const originOption = originOptions.find(([key]) => key === originKey)?.[1];
  const recordedOrigin: RecordedOrigin | undefined = originOption
    ? { source_sha: originOption.sha, kind: "visit", id: originOption.id }
    : undefined;
  const parsedPoint: Point | null =
    lat.trim() && lng.trim() && validPoint([Number(lng), Number(lat)]) ? [Number(lng), Number(lat)] : null;
  const place: PlaceChoice | null =
    mode === "existing"
      ? chosenPlace
        ? {
            place_id: chosenPlace.place_id,
            place_revision: chosenPlace.place_revision,
            ...(recordedOrigin ? { recorded_origin: recordedOrigin } : {}),
          }
        : null
      : label.trim() && parsedPoint
        ? {
            label: label.trim(),
            address: address.trim() || null,
            point: parsedPoint,
            ...(recordedOrigin ? { recorded_origin: recordedOrigin } : {}),
          }
        : null;
  const attribution = { operator: operator.trim(), method: "operator_supplied" as const };
  const commandBody = undoId
    ? { change_id: undoId, expected_revision: current?.registry_revision, reason: reason.trim(), attribution }
    : { targets, place, expected_revision: current?.registry_revision, reason: reason.trim(), attribution };
  const fingerprint = JSON.stringify([undoId ? "undo" : "assign", commandBody]);
  const preview = prepared?.fingerprint === fingerprint ? prepared.data : null;
  const previewRequest = useMutation({
    mutationFn: (body: { undo: boolean; value: unknown }) =>
      registryRequest<Preview>(`${sourcePath}/${body.undo ? "undo-preview" : "preview"}`, body.value),
  });
  const commit = useMutation({
    mutationFn: async (value: Preview) => {
      const answer = await registryRequest<Receipt>(`${sourcePath}/commit`, {
        preview_hash: value.preview_hash,
        expected_revision: value.expected_revision,
        command: value.command,
      });
      if (
        !answer ||
        typeof answer.revision !== "number" ||
        typeof answer.affected_count !== "number" ||
        typeof answer.assignment_count !== "number"
      )
        throw new Error("Commit returned an incomplete receipt. Refresh verification before another action.");
      return answer;
    },
    onSuccess: (result, submitted) => {
      setPrepared(null);
      setReceipt(result);
      setUndoId(null);
      setReason("");
      const resolved = submitted.place && typeof submitted.place === "object" ? (submitted.place as Fields) : null;
      const destination =
        resolved && typeof resolved.place_id === "string" && typeof resolved.label === "string"
          ? { placeId: resolved.place_id, label: resolved.label }
          : undefined;
      onSaved(result.revision, {
        operation: submitted.command.operation === "undo" ? "undo" : "assign",
        affectedCount: result.affected_count,
        destination,
      });
      void state.refetch();
      void places.refetch();
    },
  });
  const edit = () => {
    setPrepared(null);
    setValidation("");
    setReceipt(null);
    previewRequest.reset();
    commit.reset();
  };
  const previewChanges = async () => {
    setValidation("");
    setReceipt(null);
    if (!current) {
      setValidation("Read the current verification revision before previewing changes.");
      return;
    }
    if (!undoId && targets.length > 1000) {
      setValidation("The preview supports at most 1,000 explicit record roles. Narrow the selection first.");
      return;
    }
    if (!undoId && (!targets.length || (bulk && selectionError))) {
      setValidation(selectionError || "Choose a supported record and explicit role.");
      return;
    }
    if (!undoId && !place) {
      setValidation(
        mode === "new"
          ? "Enter a place name and a valid latitude/longitude position."
          : "Choose an existing owner place."
      );
      return;
    }
    if (!operator.trim()) {
      setValidation("Enter the operator attribution explicitly. No identity is inferred.");
      return;
    }
    if (!reason.trim()) {
      setValidation("Enter a reason for this change.");
      return;
    }
    try {
      const answer = await previewRequest.mutateAsync({ undo: !!undoId, value: commandBody });
      if (
        !answer ||
        typeof answer.preview_hash !== "string" ||
        typeof answer.expected_revision !== "number" ||
        typeof answer.affected_count !== "number" ||
        typeof answer.assignment_count !== "number" ||
        !Array.isArray(answer.targets) ||
        !answer.command ||
        typeof answer.command !== "object"
      ) {
        setValidation("The preview returned an incomplete contract. Refresh verification before continuing.");
        return;
      }
      setPrepared({ fingerprint, data: answer });
    } catch {
      /* Mutation state shows the exact API error; no assignments or owner places are written by preview. */
    }
  };
  const assignment = current?.assignment?.active ? current.assignment : null;
  const singleView = !bulk && record.kind !== "path";
  return (
    <section className="pw-geo-verified-location" aria-label="Verified location">
      <header className="pw-geo-verified-heading">
        <h4>Verified location</h4>
        <span>{record.kind}</span>
      </header>
      <fieldset className="pw-geo-verified-fields" disabled={commit.isPending}>
        {record.kind === "activity" && !bulk ? (
          <label>
            Activity endpoint
            <select
              value={activityRole}
              onChange={(event) => {
                edit();
                setActivityRole(event.target.value);
              }}
            >
              <option value="">Choose start or end</option>
              <option value="start">Start</option>
              <option value="end">End</option>
            </select>
          </label>
        ) : null}
        {record.kind === "path" ? (
          <p className="pw-geo-verified-note">
            A path has no single verified location. Select its actual point records, then explicitly enable the selected
            points below.
          </p>
        ) : null}
        {record.role && record.kind !== "activity" && !individual && record.kind !== "path" ? (
          <p className="pw-geo-error">The role “{record.role}” is not assignable by this API.</p>
        ) : null}
        {selectedRecords.length && !explicitSelection ? (
          <label className="pw-geo-verified-bulk">
            <input
              type="checkbox"
              checked={bulk}
              onChange={(event) => {
                edit();
                setBulk(event.target.checked);
              }}
            />
            Use explicit selection ({selectedRecords.length.toLocaleString()} entries)
          </label>
        ) : null}
        {explicitSelection ? (
          <p className="pw-geo-verified-note">
            {targets.length} explicitly selected records. Review the preview before saving.
          </p>
        ) : null}
        {bulk && selectionError ? <p className="pw-geo-error">{selectionError}</p> : null}
        {!bulk && record.kind !== "path" ? (
          <p className="pw-geo-verified-note">
            Default: this record
            {individual?.role === "start" || individual?.role === "end" ? `’s ${individual.role}` : ""} only. Other
            occurrences stay unchanged.
          </p>
        ) : null}
        {state.isFetching && !current ? (
          <p className="pw-geo-verified-note" role="status">
            Reading verification and history…
          </p>
        ) : null}
        {state.error ? (
          <p className="pw-geo-error" role="alert">
            Verification read failed. {geoErrorText(state.error)}
          </p>
        ) : null}
        {current && singleView ? (
          <div className="pw-geo-verified-comparison">
            <div>
              <span className="pw-geo-verified-label">Recorded</span>
              <LocationValue {...current.recorded} empty="No recorded label supplied" />
            </div>
            <span className="pw-geo-verified-arrow" aria-hidden="true">
              →
            </span>
            <div>
              <span className="pw-geo-verified-label">Verified location</span>
              <LocationValue
                label={assignment?.label}
                address={assignment?.address}
                point={assignment?.point}
                empty="Not verified"
              />
              {assignment ? (
                <small>
                  Assignment revision {assignment.revision} · place revision {assignment.place_revision}
                </small>
              ) : (
                <small>Uses its recorded location until you assign a correction.</small>
              )}
            </div>
          </div>
        ) : null}
        {current && bulk ? (
          <p className="pw-geo-verified-note">
            Preview shows how the selected records will change before anything is saved.
          </p>
        ) : null}
        {undoId ? (
          <div className="pw-geo-verified-undo">
            <p>
              Previewing undo of change <span>{undoId}</span>. Its original records may include a bulk selection.
            </p>
            <button
              type="button"
              className="pw-geo-btn"
              onClick={() => {
                edit();
                setUndoId(null);
              }}
            >
              Back to assignment
            </button>
          </div>
        ) : (
          <>
            <div className="pw-geo-seg" role="group" aria-label="Verified place choice">
              <button
                type="button"
                aria-pressed={mode === "existing"}
                onClick={() => {
                  edit();
                  setMode("existing");
                }}
              >
                Saved place
              </button>
              <button
                type="button"
                aria-pressed={mode === "new"}
                onClick={() => {
                  edit();
                  setMode("new");
                }}
              >
                New place
              </button>
            </div>
            {places.error ? (
              <p className="pw-geo-error" role="alert">
                Saved places could not be read. {geoErrorText(places.error)}
              </p>
            ) : null}
            {mode === "existing" ? (
              <>
                <label>
                  Find saved place
                  <input
                    type="search"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Name or address"
                  />
                </label>
                <label>
                  Saved place
                  <select
                    value={placeId}
                    disabled={places.isFetching && !places.data}
                    onChange={(event) => {
                      edit();
                      setPlaceId(event.target.value);
                    }}
                  >
                    <option value="">{places.isPending ? "Reading saved places…" : "Choose a saved place"}</option>
                    {chosenPlace && !matches.includes(chosenPlace) ? (
                      <option value={chosenPlace.place_id}>
                        {chosenPlace.label} · {chosenPlace.address || chosenPlace.place_id}
                      </option>
                    ) : null}
                    {matches.map((item) => (
                      <option key={item.place_id} value={item.place_id}>
                        {item.label} · {item.address || item.place_id}
                      </option>
                    ))}
                  </select>
                </label>
                {chosenPlace ? (
                  <p className="pw-geo-verified-note">
                    {pointText(chosenPlace.point)} · place revision {chosenPlace.place_revision}
                  </p>
                ) : places.data && !listedPlaces.length ? (
                  <p className="pw-geo-verified-note">No saved places yet. Choose New place to create one.</p>
                ) : null}
              </>
            ) : (
              <>
                <label>
                  Place name
                  <input
                    value={label}
                    onChange={(event) => {
                      edit();
                      setLabel(event.target.value);
                    }}
                  />
                </label>
                <label>
                  Address
                  <input
                    value={address}
                    onChange={(event) => {
                      edit();
                      setAddress(event.target.value);
                    }}
                  />
                </label>
                <div className="pw-geo-verified-position">
                  <label>
                    Latitude (WGS84)
                    <input
                      type="number"
                      min={-90}
                      max={90}
                      step="any"
                      value={lat}
                      onChange={(event) => {
                        edit();
                        setLat(event.target.value);
                      }}
                    />
                  </label>
                  <label>
                    Longitude (WGS84)
                    <input
                      type="number"
                      min={-180}
                      max={180}
                      step="any"
                      value={lng}
                      onChange={(event) => {
                        edit();
                        setLng(event.target.value);
                      }}
                    />
                  </label>
                </div>
                {singleView && validPoint(current?.recorded?.point) ? (
                  <button
                    type="button"
                    className="pw-geo-btn"
                    onClick={() => {
                      edit();
                      setLat(String(current.recorded.point![1]));
                      setLng(String(current.recorded.point![0]));
                    }}
                  >
                    Use this record’s recorded position
                  </button>
                ) : null}
                <p className="pw-geo-verified-note">
                  Preview shows the affected records before you save the place and correction.
                </p>
              </>
            )}
            {chosenPlace && mode === "existing" && chosenPlace.recorded_origins?.length ? (
              <details className="pw-geo-verified-origin">
                <summary>Recorded destination origins ({chosenPlace.recorded_origins.length})</summary>
                <pre>{JSON.stringify(chosenPlace.recorded_origins, null, 2)}</pre>
              </details>
            ) : null}
            {originOptions.length ? (
              <>
                <label>
                  Find recorded destination
                  <input
                    type="search"
                    value={originSearch}
                    onChange={(event) => setOriginSearch(event.target.value)}
                    placeholder="Search all recorded places by name or address"
                  />
                </label>
                <label>
                  Combine with an existing destination (optional)
                  <select
                    value={originKey}
                    onChange={(event) => {
                      edit();
                      setOriginKey(event.target.value);
                    }}
                  >
                    <option value="">Choose a recorded destination, or leave separate</option>
                    {visibleOrigins.map(([key, option]) => (
                      <option key={key} value={key}>
                        {[
                          option.label || option.id,
                          option.address && option.address !== option.label ? option.address : undefined,
                          option.start_et,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </option>
                    ))}
                  </select>
                </label>
                <p className="pw-geo-verified-note">
                  Choose a destination to group its existing visits with these corrections. Their original data stays
                  unchanged.
                </p>
                {mode === "new" && recordedOrigin ? (
                  <button
                    type="button"
                    className="pw-geo-btn"
                    onClick={() => {
                      const option = recordedOriginCandidates.find(
                        (item) => item.sha === recordedOrigin.source_sha && item.id === recordedOrigin.id
                      );
                      if (!option) return;
                      edit();
                      setLabel(option.label ?? "");
                      setAddress(option.address ?? "");
                      if (validPoint(option.point)) {
                        setLat(String(option.point[1]));
                        setLng(String(option.point[0]));
                      } else {
                        setLat("");
                        setLng("");
                      }
                    }}
                  >
                    Use destination name and position
                  </button>
                ) : null}
              </>
            ) : null}
          </>
        )}
        <label>
          Verified by
          <input
            value={operator}
            autoComplete="off"
            onChange={(event) => {
              edit();
              setOperator(event.target.value);
            }}
            placeholder="Enter operator name"
          />
        </label>
        <label>
          Reason
          <textarea
            value={reason}
            rows={2}
            onChange={(event) => {
              edit();
              setReason(event.target.value);
            }}
          />
        </label>
        <div className="pw-geo-verified-actions">
          <button
            type="button"
            className="pw-geo-btn"
            disabled={
              !current || previewRequest.isPending || (!undoId && !targets.length) || (bulk && !!selectionError)
            }
            onClick={() => {
              void previewChanges();
            }}
          >
            {previewRequest.isPending ? "Preparing preview…" : undoId ? "Preview undo" : "Preview affected records"}
          </button>
          <button
            type="button"
            className="pw-geo-btn"
            disabled={state.isFetching || places.isFetching}
            onClick={() => {
              edit();
              if (anchor) void state.refetch();
              void places.refetch();
            }}
          >
            Refresh verification
          </button>
        </div>
        {validation ? (
          <p className="pw-geo-error" role="alert">
            {validation}
          </p>
        ) : null}
        {previewRequest.error ? (
          <p className="pw-geo-error" role="alert">
            Preview failed. {geoErrorText(previewRequest.error)}
          </p>
        ) : null}
        {preview ? (
          <div className="pw-geo-verified-preview" aria-label="Verification change preview">
            <strong>
              {preview.affected_count.toLocaleString()}{" "}
              {preview.targets.every((target) => target.kind === "visit") ? "visit" : "record"}
              {preview.affected_count === 1 ? "" : "s"} selected for {undoId ? "undo" : "correction"}
            </strong>
            <p>Only the selected records will be corrected. Original data is retained.</p>
            {preview.group_preview ? (
              <div className="pw-geo-verified-group-preview">
                <span>
                  <strong>{preview.group_preview.recorded_destination_occurrences.toLocaleString()}</strong> existing
                  records at the destination
                </span>
                <span>
                  <strong>{preview.group_preview.assignment_occurrences.toLocaleString()}</strong> corrected records
                </span>
                <span>
                  <strong>{preview.group_preview.combined_occurrences.toLocaleString()}</strong> records in the combined
                  location group
                </span>
                <p>Existing destination records keep their original positions and verification status.</p>
              </div>
            ) : null}
            <details>
              <summary>Selected records ({preview.targets.length.toLocaleString()})</summary>
              <ul>
                {preview.targets.map((target, index) => (
                  <li key={index}>
                    {target.kind} · {target.id} · {target.role}
                    {target.occurrence_key ? ` · ${target.occurrence_key}` : ""}
                  </li>
                ))}
              </ul>
            </details>
            <details>
              <summary>{undoId ? "Undo audit details" : "Destination and audit details"}</summary>
              <pre>{JSON.stringify({ place: preview.place, command: preview.command }, null, 2)}</pre>
            </details>
            <button
              type="button"
              className="pw-geo-btn pw-geo-primary"
              disabled={commit.isPending || preview.affected_count < 1}
              onClick={() => {
                commit.mutate(preview);
              }}
            >
              {commit.isPending ? "Committing…" : undoId ? "Confirm undo" : "Confirm verified location"}
            </button>
          </div>
        ) : null}
        {commit.error ? (
          <p className="pw-geo-error" role="alert">
            Commit failed. {geoErrorText(commit.error)} Refresh verification and preview again if the revision changed.
          </p>
        ) : null}
        {receipt ? (
          <p className="pw-geo-verified-note" role="status">
            Committed revision {receipt.revision} for {receipt.affected_count} source occurrence
            {receipt.affected_count === 1 ? "" : "s"}.
          </p>
        ) : null}
        {singleView && current ? (
          <details className="pw-geo-verified-history">
            <summary>Assignment history ({current.history.length})</summary>
            {current.history.length ? (
              <ol>
                {current.history.map((change) => (
                  <li key={change.change_id}>
                    <strong>Revision {change.revision}</strong>
                    <span>
                      {change.created_at} · {change.attribution.operator} (operator supplied)
                    </span>
                    <p>{change.reason}</p>
                    <details>
                      <summary>Before / after and change identity</summary>
                      <pre>{JSON.stringify(change, null, 2)}</pre>
                    </details>
                    <button
                      type="button"
                      className="pw-geo-btn"
                      onClick={() => {
                        edit();
                        setUndoId(change.change_id);
                        setReason("");
                      }}
                    >
                      Undo this change…
                    </button>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="pw-geo-verified-note">No assignment history for this record and role.</p>
            )}
          </details>
        ) : null}
      </fieldset>
    </section>
  );
}
