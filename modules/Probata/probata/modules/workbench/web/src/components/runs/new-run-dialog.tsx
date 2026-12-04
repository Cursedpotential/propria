// New Run uses the same context-intake surface as /intake, never the legacy Python run port.
import { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { listFiles } from "@/lib/api-client";
import { useNewRunDialog } from "@/lib/new-run-dialog-context";
import type { StagedFile } from "@/lib/shared/types";

export function NewRunDialog() {
  const { open, prefill, closeNewRun } = useNewRunDialog();
  const [files, setFiles] = useState<StagedFile[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      setSelectedId(prefill?.stagedId ?? "");
      setError(null);
      setLoading(true);
      listFiles({ status: "staged" })
        .then((rows) => {
          if (!cancelled) setFiles(rows);
        })
        .catch((reason) => {
          if (!cancelled)
            setError(`Staged sources could not be listed: ${String((reason as Error)?.message ?? reason)}`);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    });
    return () => {
      cancelled = true;
    };
  }, [open, prefill]);
  const staged = files.find((file) => file.id === selectedId);
  return (
    <Dialog open={open} onOpenChange={(next) => !next && closeNewRun()}>
      <DialogContent className="max-h-[95vh] overflow-y-auto sm:max-w-[95vw]">
        <DialogHeader>
          <DialogTitle>New context import</DialogTitle>
          <DialogDescription>
            Use the engine intake flow. Context ingestion does not promote evidence or create custody.
          </DialogDescription>
        </DialogHeader>
        <p className="text-sm">
          Choose files on the{" "}
          <a className="underline" href="/sources">
            Sources screen
          </a>
          , mark them, then process the package.{" "}
          {staged ? `Staged file ${staged.name} is already in the workbench inventory.` : ""}
        </p>
        {error && <p role="alert">{error}</p>}
        {loading && <p role="status">Loading staged sources…</p>}
      </DialogContent>
    </Dialog>
  );
}
