/** Build the Intake RegisterUnitCommand from files the owner selected in the B2 vault.
 * Inputs: pinned vault objects and the name/notes entered after selection. Outputs: a command shaped exactly
 * like RegisterUnitCommand/UnitDeclaration/MemberSource in unit_models.py. Effects: none (pure); no bytes are copied.
 */
import type { ProfferSourceObject, ProfferSourcePrefix } from "./shared/types";
import type { RegisterMember, RegisterUnitCommand } from "./unit-catalog-client";

/** A vault file together with the exact provider version read by getProfferSourceVersion. */
export interface PinnedVaultFile { object: ProfferSourceObject; provider_version_id: string; byte_length: number; etag: string }

export interface DeclarationInput {
  requestKey: string;
  name: string;
  notes: string;
  rootId: string;
  /** Folder (prefix) the files were selected from; "" is the bucket root. */
  prefix: string;
  files: PinnedVaultFile[];
  /** True when the owner chose the whole folder rather than individual files. */
  wholeFolder: boolean;
}

/** The only source type the first run supports. */
export const FIRST_SOURCE_CATEGORY = "ai_conversation";
/** Registration scope marker for the first registered content version. */
export const FIRST_CONTENT_VERSION = "original-v1";

/** Mirror relative_path() in unit_models.py: a member path must stay relative, plain and colon-free. */
export function unsafeNativePath(path: string): string | null {
  let decoded = path;
  try { decoded = decodeURIComponent(path); } catch { return `Unreadable path encoding: ${path}`; }
  const parts = decoded.split("/");
  if (!decoded || decoded.startsWith("/") || decoded.includes("\\") || decoded.includes(":")
    || parts.some(part => part === "" || part === "." || part === "..") || [...decoded].some(ch => ch.charCodeAt(0) < 32)) {
    return `Intake cannot register this path (it must be relative and contain no ":" or "\\"): ${path}`;
  }
  return null;
}

/** Return the path of a listed object relative to the folder it was selected from. */
export function relativeKey(object: ProfferSourceObject, prefix: string): string {
  if (!object.key.startsWith(prefix)) throw new Error(`${object.key} is outside the selected folder ${prefix || "(bucket root)"}`);
  return object.key.slice(prefix.length);
}

/** Derive the folder URI from an object's own source_ref so the rooted-path check in Intake agrees by construction. */
export function folderSourceRoot(object: ProfferSourceObject, prefix: string): string {
  const relative = relativeKey(object, prefix);
  if (!object.source_ref.endsWith(relative)) throw new Error(`Source reference for ${object.key} does not end with its key; cannot derive the folder root`);
  return object.source_ref.slice(0, object.source_ref.length - relative.length).replace(/\/+$/, "");
}

/** Suggest an editable unit name from the selection; the owner may replace it after selecting. */
export function suggestUnitName(files: PinnedVaultFile[], prefix: string, wholeFolder: boolean): string {
  if (files.length === 1 && !wholeFolder) return files[0].object.name.replace(/\.[^./]+$/, "");
  const folder = prefix.split("/").filter(Boolean).pop();
  return folder || `${files.length} files`;
}

/** Build the registration command field by field.
 * unit_slug=name; boundary=independent for one file (source_root is that file) else atomic-package (source_root is the
 * selected folder); category fixed to ai_conversation; each member carries a MemberSource pinned to provider_version_id.
 * unit_id, matter_id and per-member unit_id are omitted so Go and the BFF assign the canonical identity.
 * Throws a descriptive Error when a file cannot satisfy the Intake validators.
 */
export function buildRegisterCommand(input: DeclarationInput): RegisterUnitCommand {
  const name = input.name.trim();
  if (!name) throw new Error("Name the unit before registering.");
  if (!input.files.length) throw new Error("Select at least one file.");
  const independent = input.files.length === 1 && !input.wholeFolder;
  const first = input.files[0].object;
  const sourceRoot = independent ? first.source_ref : folderSourceRoot(first, input.prefix);
  const seen = new Set<string>();
  const members: RegisterMember[] = input.files.map((file, index) => {
    if (!file.provider_version_id.trim()) throw new Error(`${file.object.key} has no pinned provider version.`);
    const relative = relativeKey(file.object, input.prefix);
    const nativePath = independent ? relative.split("/").pop()! : relative;
    const unsafe = unsafeNativePath(nativePath);
    if (unsafe) throw new Error(unsafe);
    if (seen.has(nativePath)) throw new Error(`Duplicate member path ${nativePath}`);
    seen.add(nativePath);
    if (!independent && folderSourceRoot(file.object, input.prefix) !== sourceRoot) throw new Error(`${file.object.key} does not share the selected folder root`);
    return {
      member_id: nativePath, native_path: nativePath, required: true, metadata: {},
      source: {
        source_ref: file.object.source_ref, occurrence_id: `${input.requestKey}-m${index}`, version_id: file.provider_version_id,
        provider_version_id: file.provider_version_id, source_kind: FIRST_SOURCE_CATEGORY, attribution: "owner_ai",
        metadata: { key: file.object.key, root_id: input.rootId, byte_length: file.byte_length, etag: file.etag,
          last_modified: file.object.last_modified ?? null, file_name: file.object.name },
      },
    };
  });
  return {
    request_key: input.requestKey, expected_revision: 0, mode: "LIVE",
    declaration: {
      unit_slug: name, boundary: independent ? "independent" : "atomic-package", category: FIRST_SOURCE_CATEGORY,
      content_version: FIRST_CONTENT_VERSION, member_revision: 1, revision: 1, source_root: sourceRoot, members,
      metadata: { selected_via: "vault-browser", root_id: input.rootId, prefix: input.prefix, whole_folder: input.wholeFolder, ...(input.notes.trim() ? { notes: input.notes.trim() } : {}) },
    },
  };
}

/** One listing page as the walker needs it; matches ProfferSourceBrowserResponse. */
export interface FolderPage { objects: ProfferSourceObject[]; prefixes: ProfferSourcePrefix[]; is_truncated: boolean; continuation_token?: string | null }
export type FolderLister = (prefix: string, continuationToken?: string) => Promise<FolderPage>;

/** List every object under a folder, recursing into sub-folders and following continuation tokens.
 * Inputs: an injected lister (the vault listing call). Output: all objects. Effects: one listing call per page;
 * throws if more than `cap` objects exist so a huge folder is never silently truncated into a unit.
 */
export async function collectFolderObjects(list: FolderLister, prefix: string, cap = 2000): Promise<ProfferSourceObject[]> {
  const found: ProfferSourceObject[] = [];
  const pending = [prefix];
  while (pending.length) {
    const current = pending.shift()!;
    let token: string | undefined;
    do {
      const page = await list(current, token);
      found.push(...page.objects);
      if (found.length > cap) throw new Error(`Folder holds more than ${cap} files; select a smaller folder or pick files individually.`);
      for (const child of page.prefixes) pending.push(child.prefix);
      token = page.is_truncated ? page.continuation_token ?? undefined : undefined;
      if (page.is_truncated && !token) throw new Error("The vault listing was truncated without a continuation token.");
    } while (token);
  }
  return found;
}

/** Reuse a request key only while the declaration body is byte-identical, so a retry is idempotent but an edit is not rejected as a conflict. */
export function nextRequestKey(previous: { fingerprint: string; key: string } | null, fingerprint: string, fresh: () => string): { fingerprint: string; key: string } {
  return previous && previous.fingerprint === fingerprint ? previous : { fingerprint, key: fresh() };
}
