/** Search inside the one app frame (Matt 2026-11-23 03:17 EST, review item 2A): the Workspace's top bar, rail and chat
 * dock instead of the old Probata Workbench shell; a selected cell stays in the URL. Claude Code · Opus 5.5 · 2026-11-23. */
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import SearchPage from "./page";

export default function FramedSearchPage() {
  return (
    <WorkspaceFrame current="search" crumbs={<span aria-current="page">Search</span>}>
      <SearchPage />
    </WorkspaceFrame>
  );
}
