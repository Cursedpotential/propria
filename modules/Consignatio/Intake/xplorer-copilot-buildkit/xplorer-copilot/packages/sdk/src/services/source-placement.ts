import { transport } from '../transport';

export type PlacementMode = 'LIVE' | 'DEV';
export type PlacementMethod = 'GET' | 'POST' | 'PATCH';

/** Relay one explicit shared placement action through the existing native/hosted command transport.
 * Inputs: allowlisted method/path, exact JSON object and operating mode. Output: backend record.
 * Effects: one request, without retry or local file operations. Choose for permanent placement;
 * service credentials remain in the hosted engine, never in renderer configuration.
 */
export const request = async (
  method: PlacementMethod,
  path: string,
  body: Record<string, unknown> | null = null,
  mode: PlacementMode = 'LIVE',
): Promise<unknown> => transport('intake_placement_request', { method, path, body, mode });
