import { describe, expect, it, vi } from 'vitest';
import { transport } from '../../../../../packages/sdk/src/transport';
import { request } from '../../../../../packages/sdk/src/services/source-placement';

vi.mock('../../../../../packages/sdk/src/transport', () => ({ transport: vi.fn() }));

describe('shared placement SDK command', () => {
  it('sends the same exact DTO in native and hosted transport modes', async () => {
    const payload = {
      operation_id: 'intake-one',
      unit_id: 'unit-one',
      content_version: 'version-one',
      member_revision: 2,
      expected_revision: 3,
    };
    vi.mocked(transport).mockResolvedValueOnce({ plan: payload });
    await expect(request('POST', '/plans', payload, 'LIVE')).resolves.toEqual({ plan: payload });
    expect(transport).toHaveBeenCalledWith('intake_placement_request', {
      method: 'POST',
      path: '/plans',
      body: payload,
      mode: 'LIVE',
    });
  });
  it('forwards development reads and preserves typed errors without retry', async () => {
    vi.mocked(transport)
      .mockClear()
      .mockRejectedValueOnce({ code: 'unavailable', status: 503, message: 'Backend unavailable' });
    await expect(request('GET', '/operations/intake-one', null, 'DEV')).rejects.toMatchObject({
      status: 503,
    });
    expect(transport).toHaveBeenCalledTimes(1);
    expect(transport).toHaveBeenCalledWith('intake_placement_request', {
      method: 'GET',
      path: '/operations/intake-one',
      body: null,
      mode: 'DEV',
    });
  });
});
