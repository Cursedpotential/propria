export type NativeChatGPTSelection = {
  unitId: string;
  memberId: string;
  generationId: string;
  conversationIndex?: number;
  branchHead?: string;
  messageNode?: string;
  mode?: "original" | "ingested" | "side-by-side";
};

type NativeLocation =
  | { kind: "none" }
  | { kind: "invalid"; message: string }
  | { kind: "selected"; selection: NativeChatGPTSelection; returnTo?: string };

const nativeKeys = new Set([
  "native_unit",
  "native_member",
  "native_generation",
  "native_conversation",
  "native_branch",
  "native_node",
  "native_mode",
]);
const returnPaths = new Set(["/sources", "/search", "/m/search", "/workspace"]);
const generationPattern = /^[a-f0-9]{64}$/;
const control = /[\p{Cc}\\]/u;

function internalReturn(value: string | null | undefined): string | undefined {
  return value && !control.test(value) && returnPaths.has(value.split(/[?#]/, 1)[0]) ? value : undefined;
}

function validId(value: string | null): value is string {
  return !!value && value.length <= 512 && value === value.trim() && !control.test(value);
}

/** Parse the exact native source and turn without allowing invalid pins into another reader. */
export function parseNativeChatGPTLocation(params: URLSearchParams): NativeLocation {
  const keys = [...params.keys()].filter((key) => key.startsWith("native_"));
  if (!keys.length) return { kind: "none" };
  const invalid: NativeLocation = {
    kind: "invalid",
    message: "Open a native ChatGPT export with its exact unit, member and generation.",
  };
  if (new Set(keys).size !== keys.length || keys.some((key) => !nativeKeys.has(key))) return invalid;

  const unitId = params.get("native_unit");
  const memberId = params.get("native_member");
  const generationId = params.get("native_generation");
  if (!validId(unitId) || !validId(memberId) || !generationId || !generationPattern.test(generationId)) return invalid;

  const index = params.get("native_conversation");
  const conversationIndex = index === null ? undefined : Number(index);
  if (index !== null && (!/^\d+$/.test(index) || !Number.isSafeInteger(conversationIndex))) return invalid;
  const branchHead = params.get("native_branch");
  const messageNode = params.get("native_node");
  const mode = params.get("native_mode");
  if ((branchHead !== null || messageNode !== null) && conversationIndex === undefined) return invalid;
  if (messageNode === "" || (mode !== null && mode !== "original" && mode !== "ingested" && mode !== "side-by-side"))
    return invalid;

  const returns = params.getAll("return_to");
  return {
    kind: "selected",
    selection: {
      unitId,
      memberId,
      generationId,
      ...(conversationIndex !== undefined && { conversationIndex }),
      ...(branchHead !== null && { branchHead }),
      ...(messageNode !== null && { messageNode }),
      ...(mode !== null && { mode }),
    },
    returnTo: returns.length === 1 ? internalReturn(returns[0]) : undefined,
  };
}

/** Build the native Context location with its generation, turn and safe return destination. */
export function nativeChatGPTHref(selection: NativeChatGPTSelection, returnTo?: string): string {
  const params = new URLSearchParams({
    native_unit: selection.unitId,
    native_member: selection.memberId,
    native_generation: selection.generationId,
  });
  if (selection.conversationIndex !== undefined) params.set("native_conversation", String(selection.conversationIndex));
  if (selection.branchHead !== undefined) params.set("native_branch", selection.branchHead);
  if (selection.messageNode !== undefined) params.set("native_node", selection.messageNode);
  if (selection.mode !== undefined) params.set("native_mode", selection.mode);
  const target = internalReturn(returnTo);
  if (target) params.set("return_to", target);
  return `/read?${params}`;
}
