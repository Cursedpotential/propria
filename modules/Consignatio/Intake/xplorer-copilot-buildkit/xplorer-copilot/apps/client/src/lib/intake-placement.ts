import { SourcePlacement, type PlacementMethod, type PlacementMode } from '@xplorer/sdk';

export type { PlacementMode } from '@xplorer/sdk';
export const PLACEMENT_CONTEXT_KEY = 'intake:source-placement-context:v1';
export const SOURCE_CATEGORIES = [
  'social',
  'sms',
  'calls',
  'email',
  'screenshots',
  'photos',
  'video',
  'audio',
  'geospatial',
  'financial',
  'public-record',
  'documents',
  'exports',
] as const;
export interface PlacementLocation {
  provider: string;
  bucket: string;
  key: string;
  version_id: string;
}
export interface PlacementMember {
  member_id: string;
  native_path: string;
  required: boolean;
  sha256: string;
  bytes: number;
  source: PlacementLocation;
}
export interface PlacementUnit {
  unit_id: string;
  unit_slug: string;
  identity_ref: string;
  identity_verified: boolean;
  content_version: string;
  member_revision: number;
  revision: number;
  boundary: 'independent' | 'atomic-package';
  category: string;
  package_format?: string;
  members: PlacementMember[];
}
export interface PlacementResult {
  member_id: string;
  location: PlacementLocation;
  sha256: string;
  bytes: number;
  verified: boolean;
}
export interface PlacementBlocker {
  code: string;
  message: string;
  action: string;
  unit_id?: string;
  operation_id?: string;
  member_id?: string;
}
export interface PlacementOperation {
  plan: {
    operation_id: string;
    fingerprint: string;
    unit: PlacementUnit;
    home: PlacementLocation;
    members: Array<{ member: PlacementMember; destination: PlacementLocation; retain: boolean }>;
  };
  revision: number;
  state: string;
  attempts: number;
  members: PlacementResult[];
  receipt_id?: string;
  blocker?: PlacementBlocker;
}
export interface PlacementReceipt {
  receipt_id: string;
  operation_id: string;
  fingerprint: string;
  unit_id: string;
  content_version: string;
  member_revision: number;
  home: PlacementLocation;
  members: PlacementResult[];
}
export interface PlacementContext {
  unit: string;
  operation: string;
  mode: PlacementMode;
}

/** Narrow an unknown backend object without treating arrays or moved counts as records.
 * Input: unknown JSON. Output: object or null. Effects: none; choose before shape validation.
 */
const record = (value: unknown): Record<string, unknown> | null =>
  value !== null && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;

/** Validate a shared identifier as one literal URL path segment.
 * Input: ID. Output: validity. Effects: none; choose before all record requests and saved context.
 */
export const validPlacementId = (value: unknown): value is string =>
  typeof value === 'string' &&
  /^[A-Za-z0-9_.:-]{1,256}$/.test(value) &&
  value !== '.' &&
  value !== '..';

/** Recognize exact provider coordinates, permitting empty preparation/destination fields.
 * Input: JSON. Output: shape validity. Effects: none; choose strict receipt checks for final pins.
 */
const location = (value: unknown): value is PlacementLocation => {
  const item = record(value);
  return Boolean(
    item &&
    ['provider', 'bucket', 'key', 'version_id'].every((key) => typeof item[key] === 'string'),
  );
};

/** Recognize a declared native member, including a required slot whose bytes have not arrived.
 * Input: JSON. Output: shape validity. Effects: none; required-slot completeness stays backend authority.
 */
const member = (value: unknown): value is PlacementMember => {
  const item = record(value);
  return Boolean(
    item &&
    validPlacementId(item.member_id) &&
    typeof item.native_path === 'string' &&
    typeof item.required === 'boolean' &&
    typeof item.sha256 === 'string' &&
    Number.isSafeInteger(item.bytes) &&
    Number(item.bytes) >= 0 &&
    location(item.source),
  );
};

/** Validate current unit facts from a fresh backend read, retaining exact source identity.
 * Inputs: record and expected unit ID. Output: unit or error. Effects: none; never derive IDs from paths/hashes.
 */
export const parsePlacementUnit = (value: unknown, unitId: string): PlacementUnit => {
  const unit = record(value);
  if (
    !unit ||
    unit.unit_id !== unitId ||
    !validPlacementId(unit.unit_id) ||
    typeof unit.unit_slug !== 'string' ||
    typeof unit.identity_ref !== 'string' ||
    typeof unit.identity_verified !== 'boolean' ||
    typeof unit.content_version !== 'string' ||
    !Number.isSafeInteger(unit.revision) ||
    Number(unit.revision) < 1 ||
    !Number.isSafeInteger(unit.member_revision) ||
    Number(unit.member_revision) < 1 ||
    !['independent', 'atomic-package'].includes(String(unit.boundary)) ||
    !SOURCE_CATEGORIES.includes(unit.category as (typeof SOURCE_CATEGORIES)[number]) ||
    !Array.isArray(unit.members) ||
    !unit.members.length ||
    !unit.members.every(member) ||
    new Set(unit.members.map((value) => value.member_id)).size !== unit.members.length
  ) {
    throw new Error('Invalid shared placement unit response');
  }
  return value as PlacementUnit;
};

/** Validate a member result without mistaking an unverified retained version for completion.
 * Input: JSON. Output: shape validity. Effects: none; choose during operation/receipt readback.
 */
const result = (value: unknown): value is PlacementResult => {
  const item = record(value);
  return Boolean(
    item &&
    validPlacementId(item.member_id) &&
    location(item.location) &&
    typeof item.sha256 === 'string' &&
    Number.isSafeInteger(item.bytes) &&
    Number(item.bytes) >= 0 &&
    typeof item.verified === 'boolean',
  );
};

/** Correlate a durable operation to the explicitly selected unit and operation ID.
 * Inputs: backend record and selected IDs. Output: operation or error. Effects: none; reject cross-unit resumes.
 */
export const parsePlacementOperation = (
  value: unknown,
  unitId: string,
  operationId: string,
): PlacementOperation => {
  const operation = record(value);
  const plan = record(operation?.plan);
  if (
    !operation ||
    !plan ||
    plan.operation_id !== operationId ||
    typeof plan.fingerprint !== 'string' ||
    !plan.fingerprint ||
    !location(plan.home) ||
    !Array.isArray(plan.members) ||
    !plan.members.length ||
    !plan.members.every((value) => {
      const item = record(value);
      return (
        item &&
        member(item.member) &&
        location(item.destination) &&
        typeof item.retain === 'boolean'
      );
    }) ||
    typeof operation.state !== 'string' ||
    !Number.isSafeInteger(operation.revision) ||
    !Number.isSafeInteger(operation.attempts) ||
    !(
      operation.members === null ||
      (Array.isArray(operation.members) && operation.members.every(result))
    ) ||
    (operation.receipt_id !== undefined && !validPlacementId(operation.receipt_id))
  ) {
    throw new Error('Invalid shared placement operation response');
  }
  parsePlacementUnit(plan.unit, unitId);
  const snapshot = plan.unit as PlacementUnit;
  const planned = plan.members as PlacementOperation['plan']['members'];
  if (
    new Set(planned.map((value) => value.member.member_id)).size !== planned.length ||
    snapshot.members.filter((value) => value.required || value.sha256).length !== planned.length ||
    !snapshot.members
      .filter((value) => value.required || value.sha256)
      .every((expected) =>
        planned.some(
          ({ member }) =>
            member.member_id === expected.member_id &&
            member.native_path === expected.native_path &&
            member.required === expected.required &&
            member.sha256 === expected.sha256 &&
            member.bytes === expected.bytes &&
            ['provider', 'bucket', 'key', 'version_id'].every(
              (key) =>
                member.source[key as keyof PlacementLocation] ===
                expected.source[key as keyof PlacementLocation],
            ),
        ),
      )
  ) {
    throw new Error('Placement plan does not cover its declared native membership');
  }
  return {
    ...(value as PlacementOperation),
    members: operation.members ?? [],
  } as PlacementOperation;
};

/** Check that completed receipt readback covers every immutable planned member with exact B2 versions.
 * Inputs: backend receipt and matching operation. Output: receipt or error. Effects: none; this does not admit processing.
 */
export const parsePlacementReceipt = (
  value: unknown,
  operation: PlacementOperation,
): PlacementReceipt => {
  const receipt = record(value);
  const plan = operation.plan;
  if (
    operation.state !== 'completed' ||
    !receipt ||
    receipt.receipt_id !== operation.receipt_id ||
    receipt.operation_id !== plan.operation_id ||
    receipt.unit_id !== plan.unit.unit_id ||
    receipt.content_version !== plan.unit.content_version ||
    receipt.member_revision !== plan.unit.member_revision ||
    receipt.fingerprint !== plan.fingerprint ||
    !location(receipt.home) ||
    receipt.home.provider !== plan.home.provider ||
    receipt.home.bucket !== plan.home.bucket ||
    receipt.home.key !== plan.home.key ||
    !Array.isArray(receipt.members) ||
    receipt.members.length !== plan.members.length ||
    !receipt.members.every(result) ||
    new Set(receipt.members.map((value) => value.member_id)).size !== receipt.members.length ||
    !plan.members.every(
      ({ member, destination }) =>
        receipt.members instanceof Array &&
        receipt.members.some(
          (pin) =>
            pin.member_id === member.member_id &&
            pin.verified &&
            pin.sha256 === member.sha256 &&
            pin.bytes === member.bytes &&
            pin.location.provider === 'b2' &&
            pin.location.provider === destination.provider &&
            pin.location.bucket === destination.bucket &&
            pin.location.key === destination.key &&
            Boolean(pin.location.version_id) &&
            (!destination.version_id || pin.location.version_id === destination.version_id),
        ),
    )
  ) {
    throw new Error('Completed placement receipt does not match every planned native member');
  }
  return value as PlacementReceipt;
};

/** Extract a specific upstream resolution from native object errors or hosted JSON error text.
 * Input: transport error. Output: operator message/action/context. Effects: none; choose over object stringification.
 */
export const placementFailure = (value: unknown): PlacementBlocker => {
  let decoded: unknown = value instanceof Error ? value.message : value;
  if (typeof decoded === 'string') {
    try {
      decoded = JSON.parse(decoded);
    } catch {
      /* Plain service errors remain useful. */
    }
  }
  const outer = record(decoded);
  const inner = record(outer?.detail) ?? outer;
  const blocker = record(inner?.blocker) ?? inner;
  let message = 'Placement service unavailable';
  if (typeof blocker?.message === 'string') {
    message = blocker.message;
  } else if (typeof decoded === 'string') {
    message = decoded;
  }
  return {
    code: typeof blocker?.code === 'string' ? blocker.code : 'placement_unavailable',
    message,
    action:
      typeof blocker?.action === 'string'
        ? blocker.action
        : 'Keep this unit and operation, then refresh or continue in Sources.',
    ...(typeof blocker?.unit_id === 'string' ? { unit_id: blocker.unit_id } : {}),
    ...(typeof blocker?.operation_id === 'string' ? { operation_id: blocker.operation_id } : {}),
    ...(typeof blocker?.member_id === 'string' ? { member_id: blocker.member_id } : {}),
  };
};

/** Read only navigation IDs and mode from browser storage, never unit facts or receipt authority.
 * Input: storage. Output: bounded context. Effects: read only; always reload records from the backend afterwards.
 */
export const readPlacementContext = (storage: Pick<Storage, 'getItem'>): PlacementContext => {
  try {
    const value = record(JSON.parse(storage.getItem(PLACEMENT_CONTEXT_KEY) ?? 'null'));
    return {
      unit: validPlacementId(value?.unit) ? value.unit : '',
      operation: validPlacementId(value?.operation) ? value.operation : '',
      mode: value?.mode === 'DEV' ? 'DEV' : 'LIVE',
    };
  } catch {
    return { unit: '', operation: '', mode: 'LIVE' };
  }
};

/** Build a cross-client Sources link from an explicitly configured public Sources URL.
 * Inputs: public URL and current IDs/mode. Output: URL or null. Effects: none; no guessed origin or case identity.
 */
export const sourcesPlacementUrl = (
  base: string | undefined,
  context: PlacementContext,
): string | null => {
  try {
    if (
      !base ||
      !validPlacementId(context.unit) ||
      (context.operation && !validPlacementId(context.operation))
    ) {
      return null;
    }
    const url = new URL(base);
    if (
      !['http:', 'https:'].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.search ||
      url.hash
    ) {
      return null;
    }
    url.search = new URLSearchParams({
      unit: context.unit,
      operation: context.operation,
      mode: context.mode,
    }).toString();
    return url.toString();
  } catch {
    return null;
  }
};

/** Send one placement action through the SDK with no client retry or local filesystem fallback.
 * Inputs: exact request and mode. Output: unknown backend JSON for operation-specific validation. Effects: one command.
 */
export const placementRequest = (
  method: PlacementMethod,
  path: string,
  body: Record<string, unknown> | null,
  mode: PlacementMode,
): Promise<unknown> => SourcePlacement.request(method, path, body, mode);
