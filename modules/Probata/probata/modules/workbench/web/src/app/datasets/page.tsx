/** Keep /datasets bookmarks on the same canonical Intake workspace as /workspace.
 * Inputs: existing URL coordinates. Output: shared Intake discovery/curation workflow.
 * Effects: child reads only; collection membership never replaces canonical source identity.
 */
import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";
export default function DatasetsPage() { return <UnitIntakeWorkspace initialView="datasets" />; }
