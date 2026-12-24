import type { MessageFacetOption } from "@/lib/message-workspace-data";
import { contactLabel, formatContactDisplay, type Filter } from "./message-workspace-model";

export type FilterDimension = "contact" | "platform" | "device";
export const DIMENSION_LABELS: Record<FilterDimension, string> = {
  contact: "Contact",
  platform: "Platform",
  device: "Device",
};
export function availableDimensions(showPlatform: boolean): FilterDimension[] {
  return showPlatform ? ["contact", "platform", "device"] : ["contact", "device"];
}
export function selectedFacetLabel(
  dimension: FilterDimension,
  value: string,
  options: readonly MessageFacetOption[]
): string {
  return (
    formatContactDisplay(contactLabel(options.find((option) => option.value === value)?.label, value)) ||
    `Selected ${DIMENSION_LABELS[dimension].toLowerCase()}`
  );
}
export function facetChips(filter: Filter, showPlatform: boolean) {
  return availableDimensions(showPlatform).flatMap((dimension) =>
    filter[dimension] ? [{ dimension, value: filter[dimension] }] : []
  );
}
