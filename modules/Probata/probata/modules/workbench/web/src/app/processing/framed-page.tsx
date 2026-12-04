/** Processing inside the one app frame (Matt 2026-11-23 03:17 EST, review item 2A); the rail shows it under Activity.
 * The Processing screen itself is unchanged. Claude Code · Opus 5.5 · 2026-11-23. */
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import ProcessingPage from "./page";

export default function FramedProcessingPage() {
  return (
    <WorkspaceFrame current="workflow" crumbs={<span aria-current="page">Processing</span>}>
      <ProcessingPage />
    </WorkspaceFrame>
  );
}
