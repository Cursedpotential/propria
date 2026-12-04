// Byline: Codex · GPT-6 · 2026-10-21. Controlled compositions over copied Origin UI donors.
import { useId, type ReactNode } from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "./donors/origin-ui/accordion";
import { RadioGroup, RadioGroupItem } from "./donors/origin-ui/radio-group";
import { ReviewStatusChip } from "./review-controls";

export type ReviewExtractorCoverage = {
  id: string;
  label: string;
  state: "not-run" | "running" | "available" | "partial" | "failed";
  /** Exact caller-supplied version, branch, range or other scope description. */
  scope: string;
  processed: number | null;
  total: number | null;
  unitLabel: string;
  children: ReactNode;
};

const stateLabels = {
  "not-run": "Not run",
  running: "Running",
  available: "Results available",
  partial: "Partial results",
  failed: "Failed",
} as const;

/** Describe supplied counts without inferring source completeness or replacing conflicting values.
 * Inputs: reported counts and their unit label. Output: literal coverage text.
 * Side effects: none. Use for extractor reporting, never as an ingestion or review gate.
 */
function coverageText({ processed, total, unitLabel }: ReviewExtractorCoverage) {
  const valid = (value: number | null) => value === null || (Number.isSafeInteger(value) && value >= 0);
  if (!valid(processed) || !valid(total) || (processed !== null && total !== null && processed > total)) {
    return `Conflicting coverage: processed ${String(processed)}, total ${String(total)} ${unitLabel}.`;
  }
  if (processed === null && total === null) return `Coverage unavailable (${unitLabel}).`;
  if (processed === null) return `Processed count unavailable; reported total ${total} ${unitLabel}.`;
  if (total === null) return `${processed} ${unitLabel} processed; total unavailable.`;
  return `${processed} of ${total} ${unitLabel} processed.`;
}

/** Show each extractor's supplied results and scope in independent donor disclosures.
 * Inputs: uniquely identified tools, literal counts, result bodies and optional initially open IDs.
 * Output: separately expandable sections; failures and unknown coverage remain visible when closed.
 * Side effects: disclosure state and caller-rendered callbacks only; no execution, writes or inferred pins.
 * Use inside AiMasterReader's results slot; keep original reading available independently.
 */
export function ReviewExtractionCoverage({
  tools,
  defaultOpen = [],
}: {
  tools: ReviewExtractorCoverage[];
  defaultOpen?: string[];
}) {
  if (tools.length === 0)
    return (
      <p role="status" className="p-4 text-base leading-6">
        No extractor results supplied. Original source reading remains available.
      </p>
    );
  return (
    <Accordion
      type="multiple"
      defaultValue={defaultOpen}
      className="min-w-0"
      role="region"
      aria-label="Extraction coverage by tool"
    >
      {tools.map((tool) => (
        <AccordionItem key={tool.id} value={tool.id} data-review-extractor={tool.id}>
          <AccordionTrigger className="px-3">
            <span className="min-w-0 space-y-2 break-words">
              <span className="flex flex-wrap items-center gap-2">
                <span>{tool.label}</span>
                <ReviewStatusChip
                  label={stateLabels[tool.state]}
                  tone={tool.state === "failed" ? "error" : tool.state === "partial" ? "attention" : "neutral"}
                />
              </span>
              <span className="block font-normal leading-6 text-pw-text-primary">{coverageText(tool)}</span>
            </span>
          </AccordionTrigger>
          <AccordionContent className="space-y-3 break-words px-3 text-base leading-6">
            <p className="text-sm text-pw-text-muted">Scope: {tool.scope}</p>
            {tool.children}
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}

export type ReviewMarkChoice = "leave" | "set" | "clear";
export type ReviewBulkMark = {
  id: string;
  label: string;
  choice: ReviewMarkChoice;
  description?: string;
  /** Only disables Set; Leave and Clear stay available for mixed/AI-context selections. */
  setDisabledReason?: string;
};

/** Present independent mark changes using the copied donor radio-group interaction.
 * Inputs: unique mark IDs, controlled choices, exact caller-described selection and change callback.
 * Output: one labelled Leave/Set/Clear group per mark, with visible Set restrictions.
 * Side effects: onChoiceChange only; caller owns membership, validation, preview, persistence and outcomes.
 * Use in U10 review composition; Set is never evidence admission and Leave means no requested change.
 */
export function ReviewBulkMarkChoices({
  marks,
  selectionSummary,
  onChoiceChange,
  children,
}: {
  marks: ReviewBulkMark[];
  selectionSummary: string;
  onChoiceChange: (id: string, choice: ReviewMarkChoice) => void;
  children?: ReactNode;
}) {
  const id = useId();
  return (
    <section
      aria-labelledby={`${id}-title`}
      className="min-w-0 space-y-4 rounded-pw-inset border border-pw-border-subtle p-4"
    >
      <h3 id={`${id}-title`} className="text-base font-semibold">
        Independent review marks
      </h3>
      <p className="break-words text-sm leading-6">{selectionSummary}</p>
      <p className="text-sm text-pw-text-muted">
        Leave keeps the current value; Set requests a mark; Clear requests its removal.
      </p>
      {marks.map((mark, index) => {
        const prefix = `${id}-${index}`;
        return (
          <fieldset
            key={mark.id}
            data-review-mark={mark.id}
            className="min-w-0 space-y-1 border-t border-pw-border-subtle pt-3"
          >
            <legend id={`${prefix}-label`} className="break-words pr-2 font-medium">
              {mark.label}
            </legend>
            {mark.description && (
              <p id={`${prefix}-description`} className="text-sm leading-6 text-pw-text-muted">
                {mark.description}
              </p>
            )}
            <RadioGroup
              value={mark.choice}
              orientation="horizontal"
              aria-labelledby={`${prefix}-label`}
              aria-describedby={mark.description ? `${prefix}-description` : undefined}
              onValueChange={(choice) => {
                if (choice === "leave" || choice === "clear" || (choice === "set" && !mark.setDisabledReason))
                  onChoiceChange(mark.id, choice);
              }}
              className="flex flex-wrap gap-x-5 gap-y-1"
            >
              {(["leave", "set", "clear"] as const).map((choice) => (
                <label
                  key={choice}
                  htmlFor={`${prefix}-${choice}`}
                  className="flex min-h-11 cursor-pointer items-center gap-2 text-sm"
                >
                  <RadioGroupItem
                    id={`${prefix}-${choice}`}
                    value={choice}
                    disabled={choice === "set" && Boolean(mark.setDisabledReason)}
                    aria-describedby={choice === "set" && mark.setDisabledReason ? `${prefix}-reason` : undefined}
                  />
                  {choice === "leave" ? "Leave" : choice === "set" ? "Set" : "Clear"}
                </label>
              ))}
            </RadioGroup>
            {mark.setDisabledReason && (
              <p id={`${prefix}-reason`} className="text-sm leading-6 text-pw-text-muted">
                Set unavailable: {mark.setDisabledReason}
              </p>
            )}
          </fieldset>
        );
      })}
      {children}
    </section>
  );
}
