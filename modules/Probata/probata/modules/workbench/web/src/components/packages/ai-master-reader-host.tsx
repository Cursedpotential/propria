// Byline: Codex · GPT-6 · 2026-10-21.
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ReviewResultNotice } from "@/platform-ui/review-controls";
import { loadedMaster, masterLocation, type LoadAiMaster } from "@/lib/ai-master-reader-loader";
import type { AiMasterPackage, MasterPin, MasterUnitPin } from "@/lib/ai-master-reader-model";
import { resolveMasterSource, type AiMasterSource } from "@/lib/ai-master-search";
import { AiMasterReader, type AiMasterReaderProps } from "./ai-master-reader";

export type AiMasterReaderHostProps = Omit<AiMasterReaderProps, "package" | "initialLocation" | "initialSource"> & {
  pin: MasterPin;
  load: LoadAiMaster;
  location?: MasterUnitPin;
  source?: AiMasterSource;
  onReturn: () => void;
  returnLabel?: string;
};

/** Open an exact retained generation using the host's existing read transport.
 * Inputs: pin, optional mapped unit, abortable loader and return callback.
 * Output: raw reader or explicit loading/error with retry. Effects: authorized reads only.
 * Choose for source-opening composition; keep the originating result view mounted in its host.
 */
export function AiMasterReaderHost(props: AiMasterReaderHostProps) {
  return <ReaderLoadSession key={JSON.stringify([props.pin, props.location, props.source])} {...props} />;
}

/** Isolate each location's async read so late responses cannot replace a newer location.
 * Inputs/outputs: host props. Effects: abortable load and supplied return action.
 * Use through AiMasterReaderHost; no result cache or persistence is introduced.
 */
function ReaderLoadSession({
  pin,
  load,
  location,
  source,
  onReturn,
  returnLabel = "Back to results",
  ...reader
}: AiMasterReaderHostProps) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<{ data?: AiMasterPackage; error?: string; loader?: LoadAiMaster }>({});
  const { master_id, generation } = pin;
  const unitId = location?.unit_id;
  const branchId = location?.branch_id;
  const targetMaster = location?.master_id;
  const targetGeneration = location?.generation;
  useEffect(() => {
    const controller = new AbortController();
    let current = true;
    // Resolve asynchronous loaders and synchronous adapter failures through the same error path.
    void Promise.resolve()
      .then(() => load({ master_id, generation }, controller.signal))
      .then((value) => {
        const data = loadedMaster({ master_id, generation }, value);
        if (unitId !== undefined)
          masterLocation(data, {
            master_id: targetMaster!,
            generation: targetGeneration!,
            unit_id: unitId,
            branch_id: branchId,
          });
        if (source) resolveMasterSource(data, source);
        if (current) setState({ data, loader: load });
      })
      .catch((error: unknown) => {
        if (current)
          setState({
            error: error instanceof Error ? error.message : "The retained master could not be opened.",
            loader: load,
          });
      });
    return () => {
      current = false;
      controller.abort();
    };
  }, [master_id, generation, unitId, branchId, targetMaster, targetGeneration, source, load, attempt]);
  return (
    <section aria-label="Retained master opening" className="space-y-3">
      <Button variant="outline" className="min-h-11" onClick={onReturn}>
        {returnLabel}
      </Button>
      {state.loader === load && state.data ? (
        <AiMasterReader {...reader} package={state.data} initialLocation={location} initialSource={source} />
      ) : state.loader === load && state.error ? (
        <div>
          <ReviewResultNotice state="error" message={state.error} />
          <Button
            variant="outline"
            className="mt-3 min-h-11"
            onClick={() => {
              setState({});
              setAttempt(attempt + 1);
            }}
          >
            Retry opening
          </Button>
        </div>
      ) : (
        <ReviewResultNotice state="loading" message="Opening the requested retained generation…" />
      )}
    </section>
  );
}
