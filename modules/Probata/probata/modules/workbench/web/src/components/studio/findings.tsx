import type { ReactNode } from "react";
import { CircleAlert } from "lucide-react";
import { findingText, findingTitle, missingParts } from "./studio-adapter";

/** How many missing parts one finding lists before the rest are counted. */
const MISSING_SHOWN = 300;

/** Unresolved findings and missing parts, one expandable row each (the kit's `FindingList`).
 * Inputs: findings as `{code, payload}`, optional empty text and an optional per-finding trailing node (a cell link).
 * Output: the list; a row opens to the missing parts or candidates it names, scoped to what was inspected. Effects: none.
 * Choose it wherever Cell Studio findings are shown; "unresolved" never means lost.
 */
export function StudioFindingList({
  findings,
  emptyText = "No unresolved findings.",
  renderExtra,
}: {
  findings: Array<{ code: string; payload: Record<string, unknown>; key?: string }>;
  emptyText?: string;
  renderExtra?: (index: number) => ReactNode;
}) {
  if (!findings.length) return <p className="studio-muted">{emptyText}</p>;
  return (
    <div className="studio-findings">
      {findings.map((finding, index) => {
        const missing = missingParts(finding.payload);
        return (
          <details className="studio-finding" key={finding.key ?? index}>
            <summary>
              <CircleAlert size={14} aria-hidden />
              <strong>{findingTitle(finding.code)}</strong>
              <span>{findingText(finding.payload)}</span>
              {renderExtra?.(index)}
            </summary>
            {missing.length > 0 && (
              <ul className="studio-missing">
                {missing.slice(0, MISSING_SHOWN).map((line) => (
                  <li key={line}>
                    <code>{line}</code>
                  </li>
                ))}
                {missing.length > MISSING_SHOWN && (
                  <li className="studio-muted">…{missing.length - MISSING_SHOWN} more</li>
                )}
              </ul>
            )}
          </details>
        );
      })}
    </div>
  );
}
