/**
 * Shared paste/conflict-resolution logic used by both the context-menu paste
 * action and the keyboard-shortcut paste handler in useFileOperations.
 */

import { TauriAPI, type FileEntry, type ConflictFileInfo } from '@/lib/tauri-api';
import { detectSep } from '@/lib/constants';
import { toast as rawToast } from '@/hooks/use-toast';
import type { ConflictResolution } from '@/components/dialogs/FileConflictDialog';
import { formatError } from '@/lib/file-operation-helpers';

// ── Types ────────────────────────────────────────────────────────────────────

export type ResolveConflictFn = (
  fileName: string,
  isDir: boolean,
  destination: string,
  remaining: number,
  sourceInfo?: ConflictFileInfo | null,
  destInfo?: ConflictFileInfo | null,
) => Promise<{ resolution: ConflictResolution; applyToAll: boolean }>;

export interface PasteContext {
  files: FileEntry[];
  operation: 'copy' | 'cut';
  targetPath: string;
  resolveConflict?: ResolveConflictFn;
  /** Called after each file-level activity (create, modified, etc.) */
  emitFileActivity: (type: string, path: string, name?: string, oldPath?: string) => void;
  /** Notify the app that files changed */
  emitFilesChanged: () => void;
}

export interface PasteResult {
  succeeded: number;
  skipped?: number;
  errors: string[];
  isCut: boolean;
  /** Entries that were not transferred (skipped or failed), in clipboard order. */
  remaining?: FileEntry[];
}

/**
 * Work out the clipboard after a paste.
 *
 * A copy keeps its clipboard. A cut keeps only the entries that were not
 * moved (skipped or failed), so a mixed result never drops them; it clears
 * once nothing is left. Returns `undefined` when the clipboard should stay
 * as it was (a copy, or a cut where nothing moved).
 * _Byline: Claude Code · Opus 5.5 · 2026-11-13_
 */
export const clipboardAfterPaste = (
  result: PasteResult,
): { files: FileEntry[]; operation: 'cut' } | null | undefined => {
  if (!result.isCut || result.succeeded === 0) return undefined;
  const remaining = result.remaining ?? [];
  return remaining.length === 0 ? null : { files: remaining, operation: 'cut' };
};

// ── Core paste loop ──────────────────────────────────────────────────────────

/**
 * Execute the paste operation for the given files into `targetPath`.
 * Handles conflict detection, progress toast, and per-file copy/move.
 *
 * Returns a summary so the caller can update clipboard state and show toasts.
 */
export const executePaste = async (ctx: PasteContext): Promise<PasteResult> => {
  const { files, operation, targetPath, resolveConflict, emitFileActivity, emitFilesChanged } = ctx;
  const total = files.length;
  const isCut = operation === 'cut';
  const verb = isCut ? 'Moving' : 'Copying';

  // Pre-check conflicts to get metadata for source vs destination comparison
  const conflictMap = new Map<string, { source: ConflictFileInfo; dest: ConflictFileInfo }>();
  try {
    const sourcePaths = files.map((f) => f.path);
    const conflicts = await TauriAPI.checkConflicts(sourcePaths, targetPath);
    for (const c of conflicts) {
      conflictMap.set(c.source.name, { source: c.source, dest: c.destination });
    }
  } catch {
    // If pre-check fails, fall back to per-file existence check
  }

  const progressToast =
    total > 1 ? rawToast({ title: `${verb}...`, description: `0 / ${total} items` }) : null;

  let succeeded = 0;
  let skipped = 0;
  const errors: string[] = [];
  const remaining: FileEntry[] = [];
  let applyToAllRes: ConflictResolution | null = null;
  const sep = detectSep(targetPath);

  for (let i = 0; i < total; i++) {
    const file = files[i];
    try {
      let destination = `${targetPath}${targetPath.endsWith(sep) ? '' : sep}${file.name}`;

      const normSrc = file.path.replace(/[/\\]/g, '/').toLowerCase();
      const normDst = destination.replace(/[/\\]/g, '/').toLowerCase();

      if (normSrc === normDst && !isCut) {
        destination = await TauriAPI.getRenameDest(targetPath, file.name);
      } else if (conflictMap.has(file.name) || (await TauriAPI.fileExists(destination))) {
        let resolution: ConflictResolution | null = applyToAllRes;
        if (!resolution && resolveConflict) {
          const remaining = total - i - 1;
          const conflict = conflictMap.get(file.name);
          const result = await resolveConflict(
            file.name,
            file.is_dir,
            targetPath,
            remaining,
            conflict?.source ?? null,
            conflict?.dest ?? null,
          );
          resolution = result.resolution;
          if (result.applyToAll) applyToAllRes = resolution;
        }
        if (resolution === 'skip') {
          skipped++;
          remaining.push(file);
          continue;
        }
        if (resolution === 'replace') {
          throw new Error(
            'Replacing existing files is not supported safely yet. Choose Keep both or Skip.',
          );
        }
        if (resolution !== 'keep-both') {
          throw new Error(
            'Destination already exists. Choose Keep both or Skip before transferring this file.',
          );
        }
        destination = await TauriAPI.getRenameDest(targetPath, file.name);
      }

      if (isCut) {
        await TauriAPI.moveWithProgress(file.path, destination);
        emitFileActivity('modified', destination, file.name, file.path);
      } else {
        await TauriAPI.copyWithProgress(file.path, destination);
        emitFileActivity('create', destination, file.name);
      }
      succeeded++;
    } catch (error) {
      const msg = `${file.name}: ${formatError(error)}`;
      errors.push(msg);
      remaining.push(file);
      console.error(`Paste failed for ${file.name}:`, error);
    } finally {
      if (progressToast) {
        progressToast.update({
          id: progressToast.id,
          title: `${verb}...`,
          description: `${i + 1} / ${total} items`,
        });
      }
    }
  }

  if (progressToast) progressToast.dismiss();
  emitFilesChanged();

  return { succeeded, skipped, errors, isCut, remaining };
};

// ── Toast helpers ────────────────────────────────────────────────────────────

/** Show a success or error toast after a paste operation completes. */
export const showPasteResultToast = (
  result: PasteResult,
  toast: (opts: {
    title?: string;
    description?: string;
    variant?: 'default' | 'destructive';
  }) => void,
): void => {
  const verbPast = result.isCut ? 'moved' : 'copied';
  const transferTitle = result.isCut ? 'Moved' : 'Copied';
  const skippedSummary = result.skipped ? `, ${result.skipped} skipped` : '';
  if (result.errors.length === 0) {
    toast({
      title: result.skipped ? 'Paste completed' : transferTitle,
      description: `${result.succeeded} item${result.succeeded === 1 ? '' : 's'} ${verbPast}${skippedSummary}`,
    });
  } else {
    toast({
      title: 'Paste completed with errors',
      description: `${result.succeeded} ${verbPast}${skippedSummary}, ${result.errors.length} failed: ${result.errors.slice(0, 3).join('; ')}${result.errors.length > 3 ? '...' : ''}`,
      variant: 'destructive',
    });
  }
};
