// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check, FolderOpen, ScanLine } from "lucide-react";
import { api } from "../api";
import { EmptyState, ErrorState, Loading } from "../components/State";
import { FindingList } from "../components/ContainerCard";
import { FolderTree } from "../components/FolderTree";

export function Discover() {
  const client = useQueryClient();
  const { data: roots, isPending, error } = useQuery({ queryKey: ["roots"], queryFn: api.roots });
  const [root, setRoot] = useState(""),
    [subpath, setSubpath] = useState<string | null>(null),
    [provider, setProvider] = useState("auto"),
    [zip, setZip] = useState(false),
    [recursive, setRecursive] = useState(true),
    [listing, setListing] = useState<"si" | "mount" | "">("");
  const si = useQuery({ queryKey: ["superindex"], queryFn: api.superindex, retry: false });
  const source = listing || (si.data?.configured ? "si" : "mount");
  const activeRoot = root || roots?.find((r) => r.exists)?.id || "";
  const mutation = useMutation({
    mutationFn: () =>
      source === "si"
        ? api.reassemble(activeRoot, subpath ?? "", provider)
        : api.scan(activeRoot, subpath ?? "", provider, zip, recursive),
    onSuccess: async () => {
      for (const k of ["containers", "packages", "findings", "roster", "container-view"])
        await client.invalidateQueries({ queryKey: [k] });
    },
  });
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} />;
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">DISCOVERY</div>
          <h1>Scan a folder</h1>
          <p>Browse the vault, pick any folder, scan it read-only, and review what it found below.</p>
        </div>
      </div>
      {!roots?.length ? (
        <EmptyState
          title="No authorized scan roots"
          subtitle="Set CS_SCAN_ROOTS_JSON on the API to register folders."
          icon={<FolderOpen size={27} />}
        />
      ) : (
        <section className="discovery-split">
          <div className="surface pad tree-panel">
            {roots.length > 1 && (
              <label className="root-pick">
                Root
                <select
                  value={activeRoot}
                  onChange={(e) => {
                    setRoot(e.target.value);
                    setSubpath(null);
                  }}
                >
                  {roots.map((r) => (
                    <option key={r.id} value={r.id} disabled={!r.exists}>
                      {r.name}
                      {!r.exists ? " (unavailable)" : ""}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {activeRoot && <FolderTree root={activeRoot} selected={subpath ?? "\u0000"} onSelect={setSubpath} />}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              mutation.mutate();
            }}
            className="surface pad discovery-form"
          >
            <div className="discovery-intro">
              <div className="discovery-bigicon">
                <ScanLine size={22} />
              </div>
              <div>
                <h2>Selected folder</h2>
                <p className="mono selected-path">
                  {subpath === null ? "Click a folder in the tree" : activeRoot + (subpath ? "/" + subpath : "")}
                </p>
              </div>
            </div>
            <label>
              Provider detector
              <select value={provider} onChange={(e) => setProvider(e.target.value)}>
                <option value="auto">Auto-detect source type</option>
                <option value="phone">Phone messages</option>
                <option value="snapchat">Snapchat</option>
                <option value="facebook">Facebook / Messenger</option>
                <option value="google_takeout">Google Takeout</option>
                <option value="generic">Unclassified</option>
              </select>
            </label>
            <label>
              Listing from
              <select value={source} onChange={(e) => setListing(e.target.value as "si" | "mount")}>
                <option value="si" disabled={!si.data?.configured}>
                  Folder scan, with reassembly by file-index search
                  {si.data?.configured ? "" : " (search module not configured)"}
                </option>
                <option value="mount">Files in the vault mount</option>
              </select>
            </label>
            {source === "mount" && (
              <label className="toggle-row">
                <input type="checkbox" checked={recursive} onChange={(e) => setRecursive(e.target.checked)} />
                <div>
                  <strong>Include subfolders</strong>
                  <small>Off scans only the loose files directly in this folder</small>
                </div>
              </label>
            )}
            {source === "mount" && (
              <label className="toggle-row">
                <input type="checkbox" checked={zip} onChange={(e) => setZip(e.target.checked)} />
                <div>
                  <strong>Inspect archive directories</strong>
                  <small>List ZIP members without extracting the archive</small>
                </div>
              </label>
            )}
            <button className="primary-action" type="submit" disabled={mutation.isPending || subpath === null}>
              {mutation.isPending ? "Scanning…" : "Scan this folder"}
              <ArrowRight size={17} />
            </button>
            {mutation.error && (
              <div className="error-banner">
                {mutation.error instanceof Error ? mutation.error.message : "Scan failed"}
              </div>
            )}
            {mutation.data && (
              <div className="success-banner">
                <Check size={21} />
                <div>
                  <strong>Scanned {mutation.data.source_label}</strong>
                  <span>
                    {mutation.data.candidate_containers} candidate containers · {mutation.data.candidate_packages}{" "}
                    candidate packages · {mutation.data.unresolved} unresolved findings
                    {mutation.data.stats
                      ? ` · ${String(mutation.data.stats.rows)} files listed · ${String(mutation.data.stats.objects_read)} files read · ${String(mutation.data.stats.expected_found_elsewhere)} found elsewhere · ${String(mutation.data.stats.expected_not_found)} not found`
                      : ""}
                  </span>
                </div>
              </div>
            )}
          </form>
        </section>
      )}
      {mutation.data && (
        <div className="scan-results">
          {mutation.data.candidate_container_ids.length === 0 && (
            <EmptyState title="Nothing was suggested" subtitle="See the findings below for the files that were seen." />
          )}
          {mutation.data.candidate_container_ids.length > 0 && (
            <section className="surface pad">
              <h3 className="section-subtitle">Candidates suggested</h3>
              <p>
                Candidates are suggestions, not cells. Create a cell and adopt the candidate packages you want into it.
              </p>
              <ul className="mono">
                {mutation.data.candidate_container_ids.map((id) => (
                  <li key={id}>{id}</li>
                ))}
              </ul>
            </section>
          )}
          {mutation.data.scope_findings.length > 0 && (
            <section className="surface pad">
              <h3 className="section-subtitle">Findings outside any candidate</h3>
              <FindingList findings={mutation.data.scope_findings.map((f) => ({ code: f.code, payload: f }))} />
            </section>
          )}
        </div>
      )}
    </div>
  );
}
