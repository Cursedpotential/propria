/**
 * Lazy record-level source/provider inspector for the Platform API's source-bound record-details read.
 * Inputs: source SHA, real record kind and real record id. Output: original, derived and linked provider comparisons
 * plus the complete returned payload and provenance. Effects: POST /api/geo/sources/{sha}/record-details only when
 * expanded; copy buttons write the clipboard. The POST is a read. This component makes no correction/check writes.
 * Contract: server/geo record-details envelope agreed with geo_data on 2026-11-13; provider payloads and lookup metadata
 * remain separate and are never promoted into corrected locations. Missing linked data and a failed API read differ.
 * Donor: geo-accuracy.tsx SpotDetail/SpotPanel provider comparison; unlike its first-Radar-call view, expose every entry.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { GeoApiError, geoErrorText } from "@/lib/geo-client";
import "./geo-provider-details.css";

export type GeoProviderRecordKind = "visit" | "activity" | "path" | "point";
type Fields = Record<string, unknown>;
interface ProviderRecord {
  provider: string;
  role: string;
  record_id: string;
  payload: Fields;
  lookup: Fields;
}
interface RecordDetails {
  identity: { id: string; kind: GeoProviderRecordKind; source: unknown; segment: unknown; sequence?: unknown };
  original: Fields;
  derived: Fields | null;
  graph?: { database: string; record: Fields | null };
  providers: ProviderRecord[];
  provenance: Fields;
  availability: { raw_payload: "present" | "not_retained_in_record"; notes: string[] };
}
interface Comparison {
  key: string;
  provider: string;
  role: string;
  recordId?: string;
  fields: Fields;
  status: string;
  lookup?: Fields;
}

/** Read an explicitly named field path without guessing missing claims or modifying a provider's returned data. */
function fieldAt(record: Fields, path: string): unknown {
  let value: unknown = record;
  for (const key of path.split(".")) {
    if (!value || typeof value !== "object") return undefined;
    value = (value as Fields)[key];
  }
  return value;
}
/** Display the first supplied known field; the raw disclosure preserves all fields and alternate values. */
function supplied(record: Fields, paths: string[]): unknown {
  for (const path of paths) {
    const value = fieldAt(record, path);
    if (value !== undefined && value !== null && value !== "") return value;
  }
  return undefined;
}
/** Keep structured provider values intact in text, including false and zero. */
function valueText(value: unknown): string {
  return value === null || value === undefined || value === ""
    ? "Not returned"
    : typeof value === "object"
      ? JSON.stringify(value)
      : String(value);
}
/** Show only a supported summary field; a dash leaves other schemas to their complete, untouched payloads. */
function summaryText(record: Fields, paths: string[]): string {
  const value = supplied(record, paths);
  return value === undefined ? "—" : valueText(value);
}
/** Render explicitly supplied coordinates; geospatial point arrays are longitude/latitude, as in geo-client.ts. */
function coordinateText(record: Fields): string {
  if (typeof record.lat === "number" && typeof record.lng === "number") return `lat ${record.lat}, lng ${record.lng}`;
  const point = supplied(record, [
    "result.coordinates",
    "point.coordinates",
    "location.coordinates",
    "geometry.coordinates",
  ]);
  if (Array.isArray(point) && point.length >= 2 && typeof point[0] === "number" && typeof point[1] === "number")
    return `lat ${point[1]}, lng ${point[0]}`;
  return summaryText(record, [
    "latLng",
    "location.latLng",
    "placeLocation.latLng",
    "visit.topCandidate.placeLocation.latLng",
    "point",
    "location",
  ]);
}
/** Fetch one source-checked record envelope; transport/API errors stay distinct from absent provider data. */
async function readRecordDetails(
  sha: string,
  kind: GeoProviderRecordKind,
  id: string,
  signal: AbortSignal
): Promise<RecordDetails> {
  const response = await fetch(`/api/geo/sources/${encodeURIComponent(sha)}/record-details`, {
    method: "POST",
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({ kind, id }),
  });
  if (!response.ok) {
    let message = response.statusText;
    try {
      const body = await response.json();
      message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* retain HTTP status */
    }
    throw new GeoApiError(response.status, message);
  }
  const body: unknown = await response.json();
  if (!body || typeof body !== "object") throw new Error("Record details returned an invalid envelope.");
  const detail = body as RecordDetails;
  if (
    !detail.identity ||
    detail.identity.kind !== kind ||
    !Array.isArray(detail.providers) ||
    !detail.provenance ||
    !detail.availability ||
    !Array.isArray(detail.availability.notes)
  ) {
    throw new Error("Record details returned an incomplete envelope.");
  }
  return detail;
}
/** Expand every returned provider record and every retained Radar hit; no first-call/first-hit information is discarded. */
function comparisons(detail: RecordDetails): Comparison[] {
  const rows: Comparison[] = [
    {
      key: "original",
      provider: "Original source",
      role: "Recorded payload",
      recordId: detail.identity.id,
      fields: detail.original ?? {},
      status: detail.availability.raw_payload === "present" ? "Payload retained" : "Raw payload not retained in record",
    },
  ];
  if (detail.derived)
    rows.push({
      key: "derived",
      provider: "Derived projection",
      role: "Current returned fields",
      fields: detail.derived,
      status: "Derived fields",
    });
  if (detail.graph?.record)
    rows.push({
      key: "graph",
      provider: "Graph projection",
      role: detail.graph.database,
      fields: detail.graph.record,
      status: "Derived graph fields",
    });
  for (const [index, provider] of detail.providers.entries()) {
    const statusFields = [
      [
        "Status",
        supplied(provider.payload, ["status", `${provider.provider}.call.status`]) ??
          supplied(provider.lookup, ["status"]),
      ],
      ["Answered", fieldAt(provider.payload, `${provider.provider}.call.answered`)],
      ["Empty", provider.payload.empty],
      ["Radar match", provider.lookup.radar_match],
    ].filter((entry): entry is [string, unknown] => entry[1] !== undefined && entry[1] !== null && entry[1] !== "");
    const status =
      statusFields.map(([label, value]) => `${label}: ${valueText(value)}`).join(" · ") || "Linked provider record";
    const nestedRadarHits = fieldAt(provider.payload, "radar.hits");
    const hits =
      provider.provider.toLowerCase() === "radar"
        ? Array.isArray(nestedRadarHits)
          ? nestedRadarHits
          : Array.isArray(provider.payload.hits)
            ? provider.payload.hits
            : null
        : null;
    if (hits?.length) {
      for (const [hitIndex, hit] of hits.entries())
        rows.push({
          key: `${index}:${hitIndex}`,
          provider: provider.provider,
          role: `${provider.role} · hit ${hitIndex + 1}`,
          recordId: provider.record_id,
          fields: hit && typeof hit === "object" ? (hit as Fields) : { returned_value: hit },
          status,
          lookup: provider.lookup,
        });
    } else
      rows.push({
        key: String(index),
        provider: provider.provider,
        role: provider.role,
        recordId: provider.record_id,
        fields: provider.payload,
        status: hits ? `${status} · no retained hits` : status,
        lookup: provider.lookup,
      });
  }
  return rows;
}

/** A complete returned JSON section with an explicit clipboard action, bounded until opened. */
function Payload({ title, value }: { title: string; value: unknown }) {
  const [copy, setCopy] = useState<"idle" | "copied" | "failed">("idle");
  const text = JSON.stringify(value, null, 2) ?? "null";
  const copyPayload = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopy("copied");
    } catch {
      setCopy("failed");
    }
  };
  return (
    <details className="pw-geo-provider-payload">
      <summary>{title}</summary>
      <div className="pw-geo-provider-payload-tools">
        <button
          type="button"
          className="pw-geo-btn"
          onClick={() => {
            void copyPayload();
          }}
        >
          Copy JSON
        </button>
        <span role="status">
          {copy === "copied" ? "Copied" : copy === "failed" ? "Copy failed. Select the text below to copy it." : ""}
        </span>
      </div>
      <pre tabIndex={0}>{text}</pre>
    </details>
  );
}

/** Render source/provider detail only on demand; all location claims remain read-only and retain their identities. */
export function GeoProviderDetails({ sha, kind, id }: { sha: string; kind: GeoProviderRecordKind; id: string }) {
  const [expanded, setExpanded] = useState(false);
  const record = useQuery({
    queryKey: ["geo", sha, "record-details", kind, id],
    enabled: expanded && !!sha && !!id,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) => readRecordDetails(sha, kind, id, signal),
  });
  const detail = record.data;
  const rows = detail ? comparisons(detail) : [];
  const provenanceLabels: Array<[string, string]> = [
    ["source_id", "Source record"],
    ["source_sha256", "Source SHA-256"],
    ["file_names", "Source files"],
    ["record_id", "Original record"],
    ["segment_index", "Segment"],
    ["sequence", "Sequence"],
    ["graph_record_id", "Graph record"],
  ];
  return (
    <details className="pw-geo-provider-details" onToggle={(event) => setExpanded(event.currentTarget.open)}>
      <summary>Source and provider details</summary>
      {expanded ? (
        <div className="pw-geo-provider-body">
          {!sha || !id ? (
            <p className="pw-geo-provider-note">
              A source and actual record identity are required to read provider details.
            </p>
          ) : null}
          {record.isFetching && !detail ? (
            <p role="status" className="pw-geo-provider-note">
              Reading source and linked provider records…
            </p>
          ) : null}
          {record.error ? (
            <div role="alert" className="pw-geo-error">
              Provider details could not be read. {geoErrorText(record.error)}
              <button
                type="button"
                className="pw-geo-btn"
                disabled={record.isFetching}
                onClick={() => {
                  void record.refetch();
                }}
              >
                Retry details
              </button>
            </div>
          ) : null}
          {detail ? (
            <>
              <p className="pw-geo-provider-identity">
                {detail.identity.kind} · {detail.identity.id}
              </p>
              <div
                className="pw-geo-provider-comparison"
                tabIndex={0}
                role="region"
                aria-label="Original and provider location claims"
              >
                <table>
                  <thead>
                    <tr>
                      <th>Source / role</th>
                      <th>Name</th>
                      <th>Address</th>
                      <th>Coordinates</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={row.key}>
                        <th scope="row">
                          {row.provider}
                          <span>{row.role}</span>
                          {row.recordId ? <small>{row.recordId}</small> : null}
                        </th>
                        <td>
                          {summaryText(row.fields, [
                            "place_name",
                            "google_place_name",
                            "place_label",
                            "placeLabel",
                            "displayName.text",
                            "name",
                          ])}
                        </td>
                        <td>
                          {summaryText(row.fields, [
                            "formatted_address",
                            "formattedAddress",
                            "address",
                            "google_address",
                            "address_label",
                            "addressLabel",
                          ])}
                        </td>
                        <td>{coordinateText(row.fields)}</td>
                        <td>{row.status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="pw-geo-provider-note">
                A dash means no value in the supported summary fields. Complete payloads retain all returned fields,
                lookup metadata and alternate answers.
              </p>
              {!detail.providers.length ? (
                <p className="pw-geo-provider-note">No linked provider records were returned for this record.</p>
              ) : null}
              {detail.availability.notes.length ? (
                <ul className="pw-geo-provider-notes">
                  {detail.availability.notes.map((note, index) => (
                    <li key={index}>{note}</li>
                  ))}
                </ul>
              ) : null}
              <dl className="pw-geo-provider-provenance">
                {provenanceLabels
                  .filter(([key]) => detail.provenance[key] !== undefined && detail.provenance[key] !== null)
                  .map(([key, label]) => (
                    <div key={key}>
                      <dt>{label}</dt>
                      <dd>{valueText(detail.provenance[key])}</dd>
                    </div>
                  ))}
              </dl>
              <Payload title="Complete original source record" value={detail.original} />
              {detail.derived ? <Payload title="Complete derived record" value={detail.derived} /> : null}
              {detail.graph ? <Payload title="Complete graph record" value={detail.graph} /> : null}
              {detail.providers.map((provider, index) => (
                <Payload
                  key={`${provider.record_id}:${index}`}
                  title={`${provider.provider} · ${provider.role} · complete payload and lookup`}
                  value={provider}
                />
              ))}
              <Payload
                title="Complete provenance and availability"
                value={{ identity: detail.identity, provenance: detail.provenance, availability: detail.availability }}
              />
            </>
          ) : null}
        </div>
      ) : null}
    </details>
  );
}
