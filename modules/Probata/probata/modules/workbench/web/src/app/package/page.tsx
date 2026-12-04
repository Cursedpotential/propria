/** One package, only the next step. Matt, 2026-11-23 17:15-17:24 EST: when steps happen in order the page shows only the
 * next one, a sentence and one button; a row of clickable steps is chaos; the workflow screen is only for getting through
 * the workflow, with drill-down in Context and the other screens; no progress marker ("None"); "Build this".
 * AI chats: add to cell, it reads and splits on its own, check the chunks, the Brain, what the Brain learned.
 * Phone and message packages add one confirm (device, whose device, threads, dates) after adding.
 * Route: `/package/<id>` with optional `container`, `proposal` and `workflow`. Failures replace the next step, in red,
 * with the one action that fixes it. Effects: reads, plus the one action on screen. Claude Code · Opus 5.5 · 2026-11-23.
 */
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import { PackageNextStep } from "@/components/review/package-next-step";
import { useCurrentPath } from "@/lib/router-compat";

function packageIdFromPath(path: string): string {
  const match = /^\/package\/([^/?#]+)/.exec(path);
  return match ? decodeURIComponent(match[1]) : "";
}

export default function PackagePage() {
  const packageId = packageIdFromPath(useCurrentPath());
  return (
    <WorkspaceFrame
      current="package"
      waiting={false}
      crumbs={
        <span aria-current="page" title={packageId}>
          Package
        </span>
      }
    >
      <PackageNextStep packageId={packageId} />
    </WorkspaceFrame>
  );
}
