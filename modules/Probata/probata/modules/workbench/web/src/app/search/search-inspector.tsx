/** The right-hand Inspector of the Search workspace for one selected row.
 * Inputs: the selected entry and its lane. Output: filename, full path, hashes, size, media type, source, every recorded copy, and how to open.
 * Effects: one read-only copies lookup (`GET /api/intake/discovery/copies`) by sha1, or md5 when there is no sha1; opening a file makes one
 * reader metadata request (`GET /api/proffer/source-inspection`) and opens the returned stream address in a new tab.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7).
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AppLink } from "@/lib/router-compat";
import { lookupCopies, resolveReaderUrl } from "@/lib/search-client";
import { formatDistance, formatSize, locatePath, type LaneKind, type SearchRow } from "@/lib/search-model";
import type { LaneEntry } from "./search-lane";

/** The existing Cell Studio surface (Sources, Intake mode). A plain link: it carries nothing and adds nothing. */
const CONTAINER_STUDIO_HREF = "/workspace?view=units&source_mode=intake";

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-pw-text-muted">{label}</dt>
      <dd className="break-all text-sm">{children}</dd>
    </div>
  );
}

/** Open or download one path through the existing source reader; a failure shows in words beside the buttons. */
function OpenActions({ path, row }: { path: string; row: SearchRow }) {
  const target = locatePath(path);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (row.open_url && /^\/(?!\/)[^\\]*$/.test(row.open_url)) {
    return (
      <a className="text-sm underline" href={row.open_url} target="_blank" rel="noopener noreferrer">
        {row.kind === "record" ? "Open record" : "Open exact file"}
      </a>
    );
  }
  if (!target) return <p className="text-xs text-pw-text-muted">Source location required</p>;
  const go = async (download: boolean) => {
    setBusy(true);
    setError(null);
    // Open the tab inside the click so the browser allows it, then point it at the reader address.
    const tab = download ? null : window.open("", "_blank");
    try {
      const url = await resolveReaderUrl(path, row.size, row, download);
      if (download) window.location.assign(url);
      else if (tab) tab.location.href = url;
    } catch (failure) {
      tab?.close();
      setError(failure instanceof Error ? failure.message : "The reader did not answer.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-1">
      <div className="flex gap-2">
        <Button type="button" size="sm" disabled={busy} onClick={() => void go(false)}>
          Open file
        </Button>
        <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => void go(true)}>
          Download
        </Button>
      </div>
      {error && (
        <p className="text-xs text-pw-danger" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export function SearchInspector({
  entry,
  lane,
  onClose,
  onNavigate,
}: {
  entry: LaneEntry;
  lane: LaneKind;
  onClose: () => void;
  onNavigate?: () => void;
}) {
  const { row, chunks } = entry;
  const hashed = !!(row.sha1 || row.md5);
  const copies = useQuery({
    queryKey: ["find7-copies", row.sha1 ?? "", row.md5 ?? ""],
    queryFn: ({ signal }) => lookupCopies(row, signal),
    enabled: hashed,
    retry: false,
    staleTime: 60_000,
  });
  return (
    <aside
      className="w-full shrink-0 space-y-4 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-4 lg:w-[26rem]"
      aria-label="Selected file"
    >
      <div className="flex items-start justify-between gap-2">
        <h2 className="break-all text-base font-semibold">{row.filename || row.path}</h2>
        <Button type="button" variant="ghost" size="icon-xs" aria-label="Close the inspector" onClick={onClose}>
          <X />
        </Button>
      </div>
      {row.snippet && <p className="whitespace-pre-wrap text-sm">{row.snippet}</p>}
      <dl className="space-y-2">
        <Field label="Full path">{row.path}</Field>
        <Field label="sha1">{row.sha1 || "not recorded"}</Field>
        <Field label="md5">{row.md5 || "not recorded"}</Field>
        <Field label="Size">{formatSize(row.size)}</Field>
        <Field label="Media type">{row.media_type || "not recorded"}</Field>
        <Field label="Source">{row.source || "not recorded"}</Field>
        {lane === "vectors" && row.match === "vector" && (
          <Field label="Meaning match">
            distance {formatDistance(row.score)} (lower is closer){chunks > 1 ? `, ${chunks} chunks matched` : ""}
          </Field>
        )}
      </dl>
      <OpenActions path={row.path} row={row} />
      <AppLink
        className="inline-block text-sm text-pw-accent underline underline-offset-4"
        href={CONTAINER_STUDIO_HREF}
        onClick={onNavigate}
      >
        Open in Cell Studio
      </AppLink>
      <section aria-label="Every copy">
        <h3 className="mb-1 text-sm font-semibold">Every copy</h3>
        {!hashed && <p className="text-xs text-pw-text-muted">No hash recorded — copies can&apos;t be looked up.</p>}
        {hashed && copies.isPending && (
          <p className="text-xs text-pw-text-muted" role="status">
            Looking up copies…
          </p>
        )}
        {copies.isError && (
          <p className="text-xs text-pw-danger" role="alert">
            Copies unavailable: {copies.error instanceof Error ? copies.error.message : "the lookup did not answer."}
          </p>
        )}
        {copies.data &&
          ([...(copies.data.intact_twin?.items ?? []), ...copies.data.items].length ? (
            <ul className="divide-y divide-pw-border-subtle">
              <li className="pb-1 text-xs text-pw-text-muted">
                {copies.data.items.length.toLocaleString()} recorded{" "}
                {copies.data.items.length === 1 ? "copy" : "copies"}
              </li>
              {[...(copies.data.intact_twin?.items ?? []), ...copies.data.items].map((copy, index) => (
                <li key={`${copy.path}:${index}`} className="space-y-1 py-2">
                  <div className="break-all text-sm">{copy.path}</div>
                  <div className="text-xs text-pw-text-muted">
                    Provider: {copy.source || "not recorded"} · {formatSize(copy.size)}
                  </div>
                  {copy.twin_of && (
                    <div className="text-xs text-pw-text-muted">
                      Intact twin of this scrambled file (different bytes, same name and size)
                    </div>
                  )}
                  {!copy.twin_of && copy.copy_quality && (
                    <div className="text-xs text-pw-text-muted">
                      Copy quality: {copy.copy_quality.replace("_", " ")}
                    </div>
                  )}
                  <OpenActions path={copy.path} row={copy} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-pw-text-muted">No copy is recorded for this hash.</p>
          ))}
        {!!copies.data?.omitted_bad && (
          <p className="text-xs text-pw-text-muted">
            {copies.data.omitted_bad.toLocaleString()} {copies.data.copy_quality?.replace("_", " ") ?? "known-bad"}{" "}
            {copies.data.omitted_bad === 1 ? "copy" : "copies"} not shown
          </p>
        )}
      </section>
    </aside>
  );
}
