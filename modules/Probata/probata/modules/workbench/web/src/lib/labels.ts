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

export function typeLabel(value: string | null | undefined): string {
  if (!value) return "";
  const known = ITEM_LABELS[value] || MESSAGE_MEDIUM_LABELS[value];
  if (known) return known;
  const words = value.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
