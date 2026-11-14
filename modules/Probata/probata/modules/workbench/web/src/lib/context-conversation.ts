/** Select a native conversation without changing retained rows, roles or source coordinates. */
import type { ContextRecord, NativeFields } from "./context-reader-client";

export function matchesContextConversation(record: ContextRecord, conversationId?: string): boolean {
  if (!conversationId) return true;
  const fields = record.native.fields;
  const metadata = record.locator.native_metadata;
  const id = fields && typeof fields === "object" ? (fields as NativeFields).conversation_id : undefined;
  const fallback = metadata && typeof metadata === "object" ? (metadata as NativeFields).conversation_id : undefined;
  return (id ?? fallback) === conversationId;
}
