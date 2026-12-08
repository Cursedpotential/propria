import { AppLink } from "@/lib/router-compat";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { NativeConversationList, OriginalConversation } from "./native-chat-reader";
import { PassageSearch } from "./passage-search";

export function ChatPackageReader({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  const origin = new URLSearchParams();
  for (const key of ["container", "workflow", "proposal"]) {
    const value = params.get(key);
    if (value) origin.set(key, value);
  }
  const originalMode = params.get("view") === "originals" || params.has("conversation");
  const searchParams = new URLSearchParams(params);
  for (const key of [
    "view",
    "conversation",
    "occurrence",
    "version",
    "placed",
    "member",
    "document",
    "native_id",
    "turn",
  ])
    searchParams.delete(key);
  const originalParams = new URLSearchParams(searchParams);
  originalParams.set("view", "originals");
  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-8">
      <header className="space-y-1">
        <AppLink
          className="text-sm underline"
          href={`/package/${encodeURIComponent(packageId)}${origin.size ? `?${origin}` : ""}`}
        >
          Back to Package
        </AppLink>
        <h1 className="text-3xl font-semibold">Chats</h1>
        <p className="break-all text-sm text-pw-text-muted">{packageId}</p>
      </header>
      <nav aria-label="Chats views" className="flex flex-wrap gap-3 border-b pb-2">
        <AppLink
          className="underline"
          aria-current={!originalMode ? "page" : undefined}
          href={chatReaderHref(packageId, searchParams)}
        >
          Passage search
        </AppLink>
        <AppLink
          className="underline"
          aria-current={originalMode ? "page" : undefined}
          href={chatReaderHref(packageId, originalParams)}
        >
          Original conversations
        </AppLink>
      </nav>
      {originalMode && params.get("as_of") && (
        <p role="note">Full original source, including material outside the selected knowledge view.</p>
      )}
      {!originalMode ? (
        <PassageSearch packageId={packageId} params={params} />
      ) : params.has("conversation") ? (
        <OriginalConversation key={params.toString()} packageId={packageId} params={params} />
      ) : (
        <NativeConversationList packageId={packageId} params={params} />
      )}
    </main>
  );
}
