// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { useId } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import type { Relevance } from "@/lib/review-client";

const labels: Record<Relevance, string> = { relevant: "Relevant", irrelevant: "Not relevant", unmarked: "Unmarked" };

/** Choose a file or chunk's three-state relevance with one controlled checkbox.
 * Inputs: current value, explicit change callback, optional disabled state. Output: labelled checkbox.
 * Effects: local callback only; pick on review surfaces, never as an approval/promotion receipt.
 */
export function ReviewRelevance({
  value,
  onChange,
  disabled = false,
}: {
  value: Relevance;
  onChange: (value: Relevance) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <label htmlFor={id} className="flex min-h-11 items-center gap-3 text-sm">
      <Checkbox
        id={id}
        disabled={disabled}
        checked={value === "unmarked" ? "indeterminate" : value === "relevant"}
        onCheckedChange={() =>
          onChange(value === "unmarked" ? "relevant" : value === "relevant" ? "irrelevant" : "unmarked")
        }
      />
      <span>Relevance: {labels[value]}</span>
    </label>
  );
}
