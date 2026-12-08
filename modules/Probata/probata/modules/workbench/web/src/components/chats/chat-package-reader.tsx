import { AppLink } from "@/lib/router-compat";
import { NativeConversationList, OriginalConversation } from "./native-chat-reader";

export function ChatPackageReader({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  const origin = new URLSearchParams();
  for (const key of ["container", "workflow", "proposal"]) {
    const value = params.get(key);
    if (value) origin.set(key, value);
  }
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
      {params.has("conversation") ? (
        <OriginalConversation key={params.toString()} packageId={packageId} params={params} />
      ) : (
        <NativeConversationList packageId={packageId} params={params} />
      )}
    </main>
  );
}
