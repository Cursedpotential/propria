import type { MouseEvent } from "react";
import { Database, FolderTree, MessageSquare } from "lucide-react";
import { LogicalUnitBrowser } from "@/components/units/logical-unit-browser";
import { VaultUnitPicker } from "@/components/units/vault-unit-picker";
import { ContextMessageReader } from "@/components/context/context-message-reader";
import { DatasetPanels } from "@/app/datasets/dataset-panels";
import { Button } from "@/components/ui/button";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { contextSelectionFromParams } from "@/lib/context-reader-client";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";

/** Present canonical source discovery, exact reading and RAGFlow curation as one Intake workflow.
 * Inputs: canonical context_unit/occurrence/version/generation and curation URL state.
 * Outputs: the retained logical browser, shared reader and collection/chunk panels.
 * Effects: child scoped reads/navigation; no source registration, new IDs or processing guesses.
 */
export function UnitIntakeWorkspace({ initialView = "units", embedded = false }: { initialView?: "units" | "reader" | "datasets"; embedded?: boolean }) {
  const params = useBrowserSearchParams(); const navigate = useAppNavigate();
  const requested = params.get("view") || (params.has("dataset") ? "documents" : initialView);
  const view = embedded ? initialView : requested;
  const active = view === "units" ? "units" : view === "reader" ? "reader" : "datasets";
  const selection = contextSelectionFromParams(params);
  const target = (view: string) => intakeWorkspaceHref(params, { view });

  /** Adapt only the peer browser's public exact-reader links into the shared workspace route.
   * Inputs: a real unitReaderUrl anchor. Output: identical canonical coordinates in /workspace.
   * Effects: navigation only; the untouched browser keeps its own classification/filter behavior.
   */
  function openCanonicalVersion(event: MouseEvent<HTMLDivElement>) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
    const anchor = event.target instanceof Element ? event.target.closest("a[href]") : null;
    if (!(anchor instanceof HTMLAnchorElement) || anchor.target) return;
    const url = new URL(anchor.href, window.location.origin);
    if (url.origin !== window.location.origin || url.pathname !== "/read") return;
    const pin = contextSelectionFromParams(url.searchParams);
    if (!pin?.generation_id) return;
    event.preventDefault();
    void navigate.push(intakeWorkspaceHref(params, { view: "reader", context_unit: pin.unit_id, occurrence: pin.occurrence_id, version: pin.version_id, generation: pin.generation_id, document: null, chunk: null, chunk_generation: null, chunk_revision: null, source_selection: null }));
  }

  return <div className={embedded ? "min-h-0 bg-background text-foreground" : "min-h-screen bg-background"} data-intake-workspace="canonical">
    {!embedded && <header className="space-y-4 border-b bg-card px-5 py-4"><div className="flex flex-wrap items-start justify-between gap-4"><div><h1 className="text-xl font-semibold">Intake workspace</h1><p className="mt-1 text-sm text-muted-foreground">Find a logical unit, read its exact source, and curate its retained results.</p></div><AppLink className="text-sm underline" href="/sources">Open original sources</AppLink></div>
      <nav aria-label="Intake workflow" className="flex flex-wrap gap-2"><Button variant={active === "units" ? "default" : "outline"} onClick={() => void navigate.push(target("units"))}><FolderTree size={16} />Logical units</Button><Button variant={active === "reader" ? "default" : "outline"} disabled={!selection} onClick={() => void navigate.push(target("reader"))}><MessageSquare size={16} />Source reader</Button><Button variant={active === "datasets" ? "default" : "outline"} onClick={() => void navigate.push(target(params.has("dataset") ? "documents" : "datasets"))}><Database size={16} />RAGFlow curation</Button></nav>
      {selection && <dl className="grid gap-x-5 gap-y-1 rounded border bg-background px-3 py-2 text-xs md:grid-cols-2 xl:grid-cols-4"><div className="min-w-0"><dt className="text-muted-foreground">Selected logical unit</dt><dd className="break-all">{selection.unit_id}</dd></div><div className="min-w-0"><dt className="text-muted-foreground">Occurrence</dt><dd className="break-all">{selection.occurrence_id}</dd></div><div className="min-w-0"><dt className="text-muted-foreground">Source version</dt><dd className="break-all">{selection.version_id}</dd></div><div className="min-w-0"><dt className="text-muted-foreground">Parser generation</dt><dd className="break-all">{selection.generation_id || "No generation selected"}</dd></div></dl>}
      {params.has("source_selection") && <p className="text-sm text-muted-foreground">The selected original is retained in this browser session. Choose its canonical logical unit before reading or curating its results.</p>}
    </header>}
    {active === "units" ? <div onClickCapture={openCanonicalVersion}><VaultUnitPicker /><LogicalUnitBrowser /></div> : active === "reader" ? <main className="p-4">{selection ? <ContextMessageReader selection={selection} /> : <p role="status">Choose an exact source version from Logical units.</p>}</main> : <main className="[&_.ds-app]:min-h-0 [&_.ds-top]:hidden [&_.ds-workspace]:min-h-0"><DatasetPanels /></main>}
  </div>;
}
