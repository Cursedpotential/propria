import { useEffect, useMemo, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { proposalApi, type CoverageCounts, type ExportCoverage } from "@/lib/studio-membership-client";
import { readErrorText } from "@/lib/studio-proposals";
import { packageSource, StudioFileViewer } from "./package-view";

const sectionLabels = {
  root_sections: "Export index",
  chat_history: "Chat history pages",
  snap_history: "Snap history pages",
  memories: "Memories media",
  takeout_index: "Takeout export index",
};
const findingLabels: Record<string, string> = {
  root_index_references_unresolved: "Export index references not found in scan",
  root_index_unreadable: "Could not read the export index",
  subpages_unresolved_in_scope: "Some history pages could not be resolved",
  subpage_index_unreadable: "Could not read a history index",
  memories_index_coverage: "Memories references",
  memories_index_unreadable: "Could not read the Memories index",
  takeout_export_index_unresolved: "Takeout index references not found in scan",
  takeout_index_unreadable: "Could not read a Takeout index",
  takeout_zip_uninspected: "Could not inspect a Takeout ZIP directory",
};
const coverageLabels = {
  not_verified: "Not verified",
  checked: "References checked",
  limited: "Check limited",
  unresolved: "Unresolved references",
};

function Counts({ data }: { data: CoverageCounts }) {
  const values = [
    [data.expected_count, "referenced"],
    [data.present_count, "found"],
    [data.unresolved_count, "unresolved"],
    [data.relocated_candidates, "possible matches elsewhere"],
  ] as const;
  const text = values
    .flatMap(([count, label]) => (typeof count !== "number" ? [] : [`${count.toLocaleString("en-US")} ${label}`]))
    .join(" · ");
  return text ? <span className="studio-muted"> — {text}</span> : null;
}

function ReferenceCoverage({ coverage }: { coverage?: ExportCoverage | null }) {
  return (
    <div className="grid gap-2" aria-label="Export completeness">
      <h4>
        <strong>Export completeness:</strong> {coverageLabels[coverage?.state ?? "not_verified"]}
      </h4>
      <p className="studio-muted">
        {coverage?.basis === "catalog_only"
          ? "Catalog-only scan: the detector did not inspect file contents or check references."
          : coverage && (coverage.checks.length > 0 || coverage.findings.length > 0)
            ? "These findings describe the whole scanned export, not proof that every file is in this candidate or that every ZIP is complete."
            : "No reference check is available for this scan."}
      </p>
      {!!coverage?.checks.length && (
        <ul className="grid gap-1" aria-label="Index checks">
          {coverage.checks.map((check, i) => (
            <li key={`${check.section}:${i}`}>
              {sectionLabels[check.section]}
              <Counts data={check} />
            </li>
          ))}
        </ul>
      )}
      {!!coverage?.findings.length && (
        <ul className="grid gap-1" aria-label="Findings">
          {coverage.findings.map((finding, i) => (
            <li key={`${finding.code}:${i}`}>
              {findingLabels[finding.code] ?? "Detector finding"}
              <Counts data={finding} />
            </li>
          ))}
        </ul>
      )}
      {coverage?.findings_truncated && <p className="studio-muted">Only the first 64 findings are shown.</p>}
    </div>
  );
}

export function CandidatePreview({
  id,
  title,
  panelId,
  onClose,
  onPreview,
}: {
  id: string;
  title: string;
  panelId: string;
  onClose: () => void;
  onPreview: (id: string, title: string) => void;
}) {
  const detail = useQuery({
    queryKey: ["studio", "candidate-preview", id],
    queryFn: ({ signal }) => proposalApi.candidatePackage(id, 0, signal),
    staleTime: 30_000,
    retry: false,
  });
  const source = useMemo(() => packageSource(id), [id]);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, [id]);
  const data = detail.data;
  return (
    <section id={panelId} className="mt-2 grid min-w-0 gap-3 break-words" aria-labelledby={`${panelId}-title`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 id={`${panelId}-title`} ref={heading} tabIndex={-1} className="font-semibold">
          Preview: {title}
        </h3>
        <button type="button" className="pw-button" onClick={onClose}>
          Close preview
        </button>
      </div>
      {detail.isPending && (
        <p role="status" className="studio-muted">
          Reading stored detector results…
        </p>
      )}
      {detail.isError && (
        <div role="alert">
          <p className="studio-error">Detector results unavailable. {readErrorText(detail.error)}</p>
          <button type="button" className="pw-button" onClick={() => void detail.refetch()}>
            Retry detector results
          </button>
        </div>
      )}
      {data && (
        <div className="pp-card grid gap-3">
          <dl className="flex flex-wrap gap-x-6 gap-y-2">
            <div>
              <dt className="studio-muted">Source platform</dt>
              <dd>{data.platform || data.detector_provider || "Not identified"}</dd>
            </div>
            <div>
              <dt className="studio-muted">Detected format</dt>
              <dd>{data.format || "Not identified"}</dd>
            </div>
          </dl>
          <ReferenceCoverage coverage={data.export_coverage} />
          {!!data.related_export_forms?.length && (
            <div className="grid gap-2">
              <h4>
                <strong>Possible alternate copies · not verified</strong>
              </h4>
              <p className="studio-muted">
                The detector linked these by name only. Confirm matching file paths and contents before treating them as
                duplicates. Prefer the ZIP only when its completeness is verified.
              </p>
              <ul className="grid gap-1" aria-label="Related export forms">
                {data.related_export_forms.map((form) => (
                  <li key={form.candidate_package_id}>
                    <button
                      type="button"
                      className="studio-link text-left"
                      onClick={() => onPreview(form.candidate_package_id, form.name)}
                    >
                      {form.name}
                    </button>
                    <span className="studio-muted"> · {form.form === "archive" ? "Archive" : "Extracted"}</span>
                  </li>
                ))}
              </ul>
              {data.related_export_forms_truncated && (
                <p className="studio-muted">Only the first 32 matches are shown.</p>
              )}
            </div>
          )}
        </div>
      )}
      <StudioFileViewer key={id} source={source} title="Package files" expected={data?.members_total} />
    </section>
  );
}
