import { describe, expect, it, vi } from 'vitest';
import { SourcePlacement } from '@xplorer/sdk';
import {
  PLACEMENT_CONTEXT_KEY,
  parsePlacementOperation,
  parsePlacementReceipt,
  parsePlacementUnit,
  placementFailure,
  placementRequest,
  readPlacementContext,
  sourcesPlacementUrl,
} from '@/lib/intake-placement';
import { completed, operation, receipt, unit } from './placement-fixture';

vi.mock('@xplorer/sdk', () => ({ SourcePlacement: { request: vi.fn() } }));

describe('native shared placement contract', () => {
  it('keeps catalog identity independent of highlighted paths and equal content', () => {
    expect(parsePlacementUnit(unit, unit.unit_id)).toEqual(unit);
    expect(() =>
      parsePlacementUnit({ ...unit, boundary: 'atomic_package' }, unit.unit_id),
    ).toThrow();
    expect(() => parsePlacementUnit(unit, 'other-acquisition')).toThrow();
    expect(() => parsePlacementUnit(2, unit.unit_id)).toThrow();
  });
  it('rejects a complete-looking plan that omitted required native parts', () => {
    expect(() =>
      parsePlacementOperation(
        { ...operation, plan: { ...operation.plan, members: operation.plan.members.slice(0, 1) } },
        unit.unit_id,
        operation.plan.operation_id,
      ),
    ).toThrow('declared native membership');
    expect(() =>
      parsePlacementOperation(operation, 'other-unit', operation.plan.operation_id),
    ).toThrow();
    expect(() => parsePlacementOperation(operation, unit.unit_id, 'other-operation')).toThrow();
  });
  it('accepts unreceived preparation slots but not a plan that borrows received membership', () => {
    const missing = {
      ...unit,
      members: [
        ...unit.members,
        {
          ...unit.members[0],
          member_id: 'missing-part',
          native_path: 'native/part003.zip',
          sha256: '',
          source: { provider: '', bucket: '', key: '', version_id: '' },
        },
      ],
    };
    expect(parsePlacementUnit(missing, unit.unit_id).members).toHaveLength(3);
    expect(() =>
      parsePlacementOperation(
        { ...operation, plan: { ...operation.plan, unit: missing } },
        unit.unit_id,
        operation.plan.operation_id,
      ),
    ).toThrow('declared native membership');
  });
  it('requires a completed correlated receipt and every exact verified retained version', () => {
    expect(parsePlacementReceipt(receipt, completed)).toEqual(receipt);
    for (const broken of [
      { ...receipt, members: receipt.members.slice(0, 1) },
      { ...receipt, members: receipt.members.map((pin) => ({ ...pin, verified: false })) },
      {
        ...receipt,
        members: receipt.members.map((pin) => ({
          ...pin,
          location: { ...pin.location, version_id: '' },
        })),
      },
      { ...receipt, members: receipt.members.map((pin) => ({ ...pin, sha256: 'different' })) },
      { ...receipt, content_version: 'different' },
    ]) {
      expect(() => parsePlacementReceipt(broken, completed)).toThrow('every planned native member');
    }
    expect(() => parsePlacementReceipt(receipt, operation)).toThrow();
  });
  it('saves only validated navigation IDs, never cached completion or fake authority', () => {
    const getItem = vi.fn(() =>
      JSON.stringify({
        unit: unit.unit_id,
        operation: operation.plan.operation_id,
        mode: 'DEV',
        receipt,
        identity_verified: true,
      }),
    );
    expect(readPlacementContext({ getItem })).toEqual({
      unit: unit.unit_id,
      operation: operation.plan.operation_id,
      mode: 'DEV',
    });
    expect(getItem).toHaveBeenCalledWith(PLACEMENT_CONTEXT_KEY);
    expect(readPlacementContext({ getItem: () => '{bad-json' })).toEqual({
      unit: '',
      operation: '',
      mode: 'LIVE',
    });
    expect(
      readPlacementContext({ getItem: () => JSON.stringify({ unit: '..', operation: 'x/y' }) }),
    ).toEqual({ unit: '', operation: '', mode: 'LIVE' });
  });
  it('builds the Sources link for the identical unit, operation and operating mode', () => {
    const context = {
      unit: unit.unit_id,
      operation: operation.plan.operation_id,
      mode: 'LIVE' as const,
    };
    const url = new URL(sourcesPlacementUrl('https://sources.example/workbench/sources', context)!);
    expect(url.pathname).toBe('/workbench/sources');
    expect(Object.fromEntries(url.searchParams)).toEqual(context);
    for (const base of [
      undefined,
      '/sources',
      'javascript:alert(1)',
      'https://user:secret@host/sources',
      'https://host/sources?other=1',
    ]) {
      expect(sourcesPlacementUrl(base, context)).toBeNull();
    }
  });
  it('preserves native and hosted blocker resolution and member/operation context', () => {
    const blocker = {
      code: 'missing_member',
      message: 'Part 2 is missing',
      action: 'Associate the exact native companion in Sources',
      unit_id: unit.unit_id,
      operation_id: operation.plan.operation_id,
      member_id: 'part-2',
    };
    expect(placementFailure({ detail: { blocker } })).toEqual(blocker);
    expect(placementFailure(new Error(JSON.stringify({ blocker })))).toEqual(blocker);
  });
  it('sends one exact SDK command and never retries a lost execute response', async () => {
    vi.mocked(SourcePlacement.request).mockRejectedValueOnce({
      code: 'timeout',
      message: 'Response lost',
    });
    await expect(
      placementRequest('POST', `/operations/${operation.plan.operation_id}/execute`, {}, 'LIVE'),
    ).rejects.toMatchObject({ code: 'timeout' });
    expect(SourcePlacement.request).toHaveBeenCalledTimes(1);
    expect(SourcePlacement.request).toHaveBeenCalledWith(
      'POST',
      `/operations/${operation.plan.operation_id}/execute`,
      {},
      'LIVE',
    );
  });
});
