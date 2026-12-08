import { ContextMessageReader } from "@/components/context/context-message-reader";
import { ChatPackageReader } from "@/components/chats/chat-package-reader";
import { contextSelectionFromParams } from "@/lib/context-reader-client";
import { parseNativeChatGPTLocation } from "@/lib/native-chatgpt-location";
// Byline: Codex · GPT-6 · 2026-10-06
import { useEffect, type ReactElement } from "react";
import { DocumentReader } from "@/components/read/document-reader";
import { CategoryLanding } from "@/components/packages/category-landing";
import { HumanContextPreview } from "@/components/sbv/human-context-preview";
import { isHumanPreviewHandle } from "@/lib/human-context";
import { AICandidateReview } from "@/components/review/ai-candidate-review";
import {
  AiContextPackageWorkspace,
  type AiPackageReadBinding,
} from "@/components/packages/ai-context-package-workspace";
import { ContextPackageWorkspace } from "@/components/packages/context-package-workspace";
import { ReadWorkspace } from "@/components/read/read-workspace";
import { importedReadingHref, isProcessingPreview } from "@/components/read/read-location";
import { ProfferPreviewClient } from "@/components/sbv/proffer-preview-client";
import { DecodedSourceViewer } from "@/components/sbv/decoded-source-viewer";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import { useRouter } from "@tanstack/react-router";
import { rawMessageSelection, workspaceHref } from "../unit-workspace/workspace-state";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";

/** Render imported reading or the existing processing preview selected by the URL.
 * Input: source/thread/around/q or preview identifiers from the browser route.
 * Output: the Read workspace; effects: existing child queries and explicit preview actions.
 * Pick as /read and the destination of legacy review/preview redirects.
 */
export default function ReadPage({
  resolveAiPackage,
}: {
  /** Retention owner supplies exact package-to-master reads; no production resolver exists yet. */
  resolveAiPackage?: (handle: string) => AiPackageReadBinding | undefined;
} = {}): ReactElement {
  const params = useBrowserSearchParams();
  const chatPackage = params.get("chat_package");
  if (chatPackage) return <ChatPackageReader key={chatPackage} packageId={chatPackage} params={params} />;
  if (parseNativeChatGPTLocation(params).kind !== "none") {
    return <WorkspaceReaderRedirect href={workspaceHref(params, "context")} label="Context" />;
  }
  const mode = "LIVE";
  const canonicalSelection = contextSelectionFromParams(params);
  if (params.has("context_unit"))
    return canonicalSelection ? (
      <ContextMessageReader selection={canonicalSelection} />
    ) : (
      <p role="alert" className="p-4">
        Select an exact Intake unit, occurrence and source version.
      </p>
    );
  const nativeResource = params.get("resource") ?? params.get("preview_handle") ?? "";
  const documentWorkflow = params.get("document_workflow");
  if (documentWorkflow)
    return (
      <DocumentReader
        key={documentWorkflow}
        location={{
          workflow: documentWorkflow,
          version: params.get("document_version") ?? undefined,
          start: params.has("document_start") ? Number(params.get("document_start")) : undefined,
          end: params.has("document_end") ? Number(params.get("document_end")) : undefined,
          quote: params.get("document_quote") ?? undefined,
          bodyRef: params.get("document_body_ref") ?? undefined,
          returnTo: params.get("return_to") ?? undefined,
        }}
      />
    );
  const selectedPackage = params.get("package");
  if (selectedPackage) {
    const binding = resolveAiPackage?.(selectedPackage);
    return binding ? (
      <AiContextPackageWorkspace handle={selectedPackage} binding={binding} />
    ) : (
      <ContextPackageWorkspace
        key={selectedPackage}
        handle={selectedPackage}
        original={
          isHumanPreviewHandle(selectedPackage) ? (
            <HumanContextPreview key={selectedPackage} handle={selectedPackage} mode={mode} />
          ) : undefined
        }
        headerActions={
          <AppLink
            className="inline-block text-sm underline"
            href={`/workspace?${new URLSearchParams({ package: selectedPackage })}`}
          >
            Open chunks in Unit Workspace
          </AppLink>
        }
      />
    );
  }
  if (isHumanPreviewHandle(nativeResource))
    return (
      <div className="space-y-3 p-4">
        <AppLink
          className="inline-block text-sm underline"
          href={`/read?${new URLSearchParams({ package: nativeResource })}`}
        >
          Open full extracted package
        </AppLink>
        <HumanContextPreview key={nativeResource} handle={nativeResource} mode={mode} />
      </div>
    );
  const rawSource = params.get("raw_message_source");
  if (rawSource) {
    if (rawMessageSelection(params)) {
      const workspace = new URLSearchParams(params);
      workspace.set("view", "messages");
      return <WorkspaceReaderRedirect href={`/workspace?${workspace}`} label="Messages" />;
    }
    const bytes = Number(params.get("bytes"));
    const root = params.get("root") ?? "";
    const key = params.get("key") ?? "";
    const etag = params.get("etag") ?? "";
    return (
      <div className="space-y-4 p-4">
        <header className="flex items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">Messages</h1>
            <p className="text-sm text-pw-text-muted">{key.split("/").at(-1)}</p>
          </div>
          <AppLink
            href={`/sources?${new URLSearchParams({ root, file: key.split("/").at(-1) ?? "" })}`}
            className="text-sm underline"
          >
            Back to Sources
          </AppLink>
        </header>
        {root && key && etag && params.has("bytes") && Number.isSafeInteger(bytes) && bytes >= 0 ? (
          <SourceMessagePreview
            key={`${rawSource}:${etag}`}
            selection={{ source_ref: rawSource, root_id: root, key, etag, byte_length: bytes }}
          />
        ) : (
          <p role="alert">Reopen this file from Sources to load its current details.</p>
        )}
      </div>
    );
  }
  const decodedSource = params.get("decoded_source_ref");
  if (decodedSource)
    return (
      <div className="space-y-4 p-4">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">Messages</h1>
            <p className="mt-1 break-all text-sm text-pw-text-muted">{decodedSource.split("/").at(-1)}</p>
          </div>
          <AppLink
            href={`/sources?${new URLSearchParams({ root: params.get("root") ?? "", file: decodedSource.split("/").at(-1) ?? "" })}`}
            className="text-sm underline underline-offset-4"
          >
            Back to Sources
          </AppLink>
        </header>
        <DecodedSourceViewer key={decodedSource} sourceRef={decodedSource} />
      </div>
    );
  const contextWorkflow = params.get("context_workflow");
  if (contextWorkflow)
    return (
      <div className="space-y-4 p-4">
        <header className="flex items-center justify-between gap-3">
          <h1 className="text-xl font-semibold">Read</h1>
          <AppLink href="/sources" className="text-sm underline underline-offset-4">
            Back to Sources
          </AppLink>
        </header>
        <AICandidateReview key={contextWorkflow} workflowId={contextWorkflow} />
      </div>
    );
  if (!isProcessingPreview(params))
    return params.has("source") || params.has("thread") || params.has("q") ? <ReadWorkspace /> : <CategoryLanding />;
  return (
    <div className="space-y-4 p-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Read</h1>
          <p className="text-sm text-pw-text-muted">Processing previews</p>
        </div>
        <AppLink href={importedReadingHref(params)} className="text-sm underline underline-offset-4">
          Back to imported reading
        </AppLink>
      </header>
      <ProfferPreviewClient />
    </div>
  );
}

/** Replace a reader bookmark with its canonical destination in the approved workspace. */
function WorkspaceReaderRedirect({ href, label }: { href: string; label: "Messages" | "Context" }) {
  const router = useRouter();
  useEffect(() => {
    void router.navigate({ href, replace: true });
  }, [href, router]);
  return (
    <p role="status" className="p-4">
      Opening {label}…
    </p>
  );
}
