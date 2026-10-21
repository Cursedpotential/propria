/** Parse the dedicated legacy catalog selection from Sources search state.
 * Inputs: URLSearchParams or its serialized query. Output: a nonnegative safe unit
 * ID or null. Effects: none; catalog IDs never alias placement unit parameters.
 * Choose this parser for `catalog_unit`, not the `unit` placement-operation key.
 */
export function catalogUnitIdFromSearch(search: string | URLSearchParams): number | null {
  const params = typeof search === "string" ? new URLSearchParams(search) : search;
  const raw = params.get("catalog_unit");
  if (raw === null || !/^\d+$/.test(raw)) return null;
  const value = Number(raw);
  return Number.isSafeInteger(value) && value >= 0 ? value : null;
}

/** Change only the selected recorded catalog unit in Sources search state.
 * Inputs: current query and nonnegative unit ID, or null to leave the panel.
 * Output: serialized query preserving every other key/value. Effects: none;
 * choose for parent/member catalog navigation, never for placement operations.
 */
export function withCatalogUnit(search: string | URLSearchParams, unitId: number | null): string {
  const params = new URLSearchParams(typeof search === "string" ? search : search.toString());
  if (unitId === null) params.delete("catalog_unit");
  else if (Number.isSafeInteger(unitId) && unitId >= 0) params.set("catalog_unit", String(unitId));
  return params.toString();
}

/** Open one explicitly joined current catalog occurrence in Sources inspection.
 * Inputs: current query and exact `vault_key` returned by the catalog join.
 * Output: serialized query with that file selected and the catalog side panel
 * closed. Effects: none; choose only for returned joined keys, never derive a
 * locator from a raw historical member path or matching bytes.
 */
export function withCatalogOccurrence(search: string | URLSearchParams, vaultKey: string): string {
  const params = new URLSearchParams(typeof search === "string" ? search : search.toString());
  params.set("file", vaultKey);
  params.delete("catalog_unit");
  return params.toString();
}
