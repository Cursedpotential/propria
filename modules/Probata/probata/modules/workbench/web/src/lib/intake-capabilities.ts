/** What the intake BFF can do today, as the Dremio Wiki and Labels components need to know it.
 * The `/api/intake` contract has no route to write a wiki or labels, so both are false and the edit controls do not appear (no placeholder buttons).
 * Flip a flag only when its route exists in the BFF and a handler is wired.
 */
export const INTAKE_CAPABILITIES = { wikiWrite: false, labelsWrite: false } as const;
