export type MessageSelectionGroup = { table: string; ids: string[] };

export function humanPreviewScope(groups: MessageSelectionGroup[]): { ids: string[]; reason: string | null } {
  const ids = groups.flatMap((group) => group.ids);
  if (groups.some((group) => group.table === "katrina_message" && group.ids.length > 0)) {
    return { ids: [], reason: "Analysis preview is not enabled for Katrina Device (Normalized)." };
  }
  if (groups.some((group) => group.table !== "message" && group.ids.length > 0)) {
    return { ids: [], reason: "Use only normalized timeline messages. Clear raw-table selections first." };
  }
  if (ids.length < 2 || ids.length > 32) {
    return { ids: [], reason: "Select 2–32 normalized messages from one conversation." };
  }
  if (new Set(ids).size !== ids.length || ids.some((id) => !id.startsWith("message:") || id.length < 9)) {
    return { ids: [], reason: "Selection contains invalid or duplicate normalized record identities." };
  }
  return { ids: [...ids], reason: null };
}

export function humanPreviewStartBody(ids: string[], matterId: string, approved: boolean) {
  const scope = humanPreviewScope([{ table: "message", ids }]);
  if (scope.reason || !matterId || !approved)
    throw new Error(scope.reason || "Select a matter and approve this scope.");
  return { message_ids: scope.ids, matter_id: matterId, approve_source_scope: true as const };
}

export function humanPreviewStageBody(ids: string[], available: string[], approved: boolean) {
  const permitted = new Set(available);
  if (
    !approved ||
    ids.length === 0 ||
    ids.length > 100 ||
    new Set(ids).size !== ids.length ||
    ids.some((id) => !permitted.has(id))
  ) {
    throw new Error("Choose and approve only readings from this exact preview.");
  }
  return { preview_ids: [...ids], approve_source_scope: true as const };
}
