import { ActivityPage } from "@/components/activity/activity-page";
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";

export default function ActivityRoutePage() {
  return (
    <WorkspaceFrame current="workflow" crumbs={<span aria-current="page">Activity</span>}>
      <ActivityPage />
    </WorkspaceFrame>
  );
}
