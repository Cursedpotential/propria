/** Open the native Processing feature from the same selected-unit card workflow.
 * Inputs: retained source coordinates in the URL. Output: native Brain/processing controls.
 * Effects: child authenticated BFF calls; no retired runner, tool catalog or context hash gate.
 */
import { ProcessingTools } from "@/components/tools/processing-tools";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";

export default function ToolsPage() {
  const params = new URLSearchParams(useBrowserSearchParams());
  params.delete("feature"); params.set("view", "workflow");
  return <div className="mx-auto w-full max-w-[1600px] space-y-5 px-5 py-6 lg:px-8 lg:py-8">
    <AppLink className="text-sm underline" href={`/workspace?${params}`}>Back to the Activity / Workflow card</AppLink>
    <ProcessingTools />
  </div>;
}
