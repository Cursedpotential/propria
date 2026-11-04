// /sources — the one Sources screen (owner, 2026-11-02): the container/package browser that the Source Package
// card expands into. The September Sources screen and the July /intake screen are retired.
"use client";

import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";

/** Open the container/package Sources screen full page.
 * Inputs: URL state read by the workspace (view, context_unit, occurrence, version, generation).
 * Output: the same Dremio-based container browser shown in the expanded Source Package card.
 * Effects: child reads only; every Sources link in the app lands here.
 */
export default function SourcesPage() {
  return (
    <div className="absolute inset-0 flex min-h-0 flex-col overflow-auto">
      <UnitIntakeWorkspace initialView="units" />
    </div>
  );
}
