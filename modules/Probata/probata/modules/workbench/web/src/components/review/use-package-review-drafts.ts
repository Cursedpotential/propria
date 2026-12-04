// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { useRef, useState } from "react";
import { packageDraftKey, type PackageReviewFile } from "./use-package-reviews";

export interface PackageFileDraft {
  file: PackageReviewFile;
  revision: number;
}
interface DraftState<T> {
  drafts: Record<string, T>;
  errors: Record<string, string>;
}
interface DraftConfig<T> {
  prefix: string;
  contract: string;
  empty: (file: PackageReviewFile) => T;
  valid: (draft: T) => boolean;
}

/** Keep per-file review drafts within their owning package using native tab storage.
 * Inputs: phase-specific prefix/contract, initializer and validator. Output: drafts, errors and synchronous save result.
 * Effects: sessionStorage reads/explicit-event writes and React state; no API or automatic submission.
 * Pick for P1/P2 recovery; every POST must follow a successful changeDraft that saves its frozen payload.
 */
export function usePackageReviewDrafts<T extends PackageFileDraft>(config: DraftConfig<T>) {
  /** Read one package record without overwriting invalid or differently versioned content.
   * Input: package ID. Output: per-file drafts; effects: storage read only.
   * Pick during initialization or before a file write so other file drafts remain intact.
   */
  function readPackage(packageId: string): Record<string, T> {
    const raw = sessionStorage.getItem(config.prefix + packageId);
    if (!raw) return {};
    const record: unknown = JSON.parse(raw);
    if (
      !record ||
      typeof record !== "object" ||
      !("contract" in record) ||
      record.contract !== config.contract ||
      !("package_id" in record) ||
      record.package_id !== packageId ||
      !("files" in record) ||
      !record.files ||
      typeof record.files !== "object" ||
      Array.isArray(record.files)
    )
      throw new Error("Package draft storage is invalid.");
    const files = record.files as Record<string, T>;
    for (const [key, draft] of Object.entries(files)) {
      if (
        !draft?.file ||
        draft.file.packageId !== packageId ||
        draft.file.fileKey !== key ||
        typeof draft.file.workflowId !== "string" ||
        !Number.isInteger(draft.revision) ||
        !config.valid(draft)
      )
        throw new Error("Package draft identity is invalid.");
    }
    return files;
  }
  /** Recover this phase's package drafts and retain individual unreadable records.
   * Inputs: none. Output: initial state; effects: reads only. Pick as a lazy state initializer.
   */
  function initialize(): DraftState<T> {
    const initial: DraftState<T> = { drafts: {}, errors: {} };
    try {
      for (let i = 0; i < sessionStorage.length; i++) {
        const key = sessionStorage.key(i);
        if (!key?.startsWith(config.prefix)) continue;
        const packageId = key.slice(config.prefix.length);
        try {
          for (const draft of Object.values(readPackage(packageId)))
            initial.drafts[packageDraftKey(draft.file)] = draft;
        } catch (error) {
          initial.errors[packageId] = error instanceof Error ? error.message : String(error);
        }
      }
    } catch (error) {
      initial.errors["*"] = error instanceof Error ? error.message : String(error);
    }
    return initial;
  }
  const [state, setState] = useState<DraftState<T>>(initialize);
  const current = useRef(state);

  /** Save an explicit edit/frozen attempt atomically for one package file.
   * Inputs: file and update. Output: true when recovery persisted; effects: storage/state writes.
   * Pick in owner event handlers or before POST; false must block dispatch.
   */
  function changeDraft(file: PackageReviewFile, update: (draft: T) => T): boolean {
    const key = packageDraftKey(file);
    const previous = current.current;
    const draft = update(previous.drafts[key] ?? config.empty(file));
    let error = "";
    try {
      const files = readPackage(file.packageId);
      sessionStorage.setItem(
        config.prefix + file.packageId,
        JSON.stringify({
          contract: config.contract,
          package_id: file.packageId,
          files: { ...files, [file.fileKey]: draft },
        })
      );
    } catch (failure) {
      error = failure instanceof Error ? failure.message : String(failure);
    }
    const next = {
      drafts: { ...previous.drafts, [key]: draft },
      errors: { ...previous.errors, [file.packageId]: error },
    };
    current.current = next;
    setState(next);
    return !error;
  }
  return { drafts: state.drafts, errors: state.errors, changeDraft };
}
