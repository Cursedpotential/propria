/** The one place a stored type, kind or state word becomes words on screen (Matt 2026-11-24 08:27-08:31: "Don't hard
 * code. Modularize. Use variables."). Known names come from their own map; any other stored word is shown with its
 * underscores as spaces and a capital first letter. Fix a label here, never on a screen. Claude Code · Opus 5.5.
 */
import { ITEM_LABELS } from "./analysis-timeline";

const MESSAGE_MEDIUM_LABELS: Record<string, string> = {
  sms: "SMS",
  mms: "MMS",
  facebook_messenger: "Facebook Messenger",
};

const PACKAGE_FORMAT_LABELS: Record<string, string> = {
  smsbackuprestore_calls_xml: "Call log XML",
  callsbackuprestore_xml: "Call log XML",
};

const WORKFLOW_LABELS: Record<string, string> = {
  ContainerPlacementWorkflow: "Package placement",
  PackageProcessWorkflow: "Package processing",
  ContainerStudioProposalWorkflow: "Cell proposal",
  ContainerStudioUploadPlaceWorkflow: "Upload and placement",
  ContainerStudioCandidatesRescanWorkflow: "Package discovery",
  UnityFilesIndexRefreshWorkflow: "File index refresh",
  PrepareUnitWorkspaceWorkflow: "Prepare workspace",
  sms_raw_scan_workflow: "Read SMS backup",
  sms_raw_copy_workflow: "Import SMS messages",
};

export function typeLabel(value: string | null | undefined): string {
  if (!value) return "";
  const known = ITEM_LABELS[value] || MESSAGE_MEDIUM_LABELS[value] || PACKAGE_FORMAT_LABELS[value] || WORKFLOW_LABELS[value];
  if (known) return known;
  const words = value.replaceAll("_", " ").replace(/([a-z])([A-Z])/g, "$1 $2");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
