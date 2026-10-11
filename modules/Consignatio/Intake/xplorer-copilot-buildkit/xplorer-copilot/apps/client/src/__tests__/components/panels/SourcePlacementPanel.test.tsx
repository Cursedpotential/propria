import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { SourcePlacement } from '@xplorer/sdk';
import SourcePlacementPanel from '@/components/panels/SourcePlacementPanel';
import { PLACEMENT_CONTEXT_KEY } from '@/lib/intake-placement';
import { completed, operation, receipt, unit } from '../../lib/placement-fixture';

vi.mock('@xplorer/sdk', () => ({ SourcePlacement: { request: vi.fn() } }));
const call = vi.mocked(SourcePlacement.request);

beforeEach(() => {
  const values = new Map<string, string>();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    clear: () => values.clear(),
  });
  call.mockReset();
  vi.unstubAllEnvs();
});

/** Load the explicitly selected existing catalog unit using the panel's actual controls.
 * Input: synthetic response. Output: loaded panel. Effects: mocked command only, no source reads.
 */
const loadUnit = async () => {
  call.mockResolvedValueOnce(unit);
  fireEvent.change(screen.getByLabelText('unitId'), { target: { value: unit.unit_id } });
  fireEvent.click(screen.getByRole('button', { name: 'load' }));
  await screen.findByText(unit.unit_slug);
};

describe('Intake permanent-placement native controls', () => {
  it('uses highlighted file names as context without registering or deriving any unit', () => {
    render(<SourcePlacementPanel selectedNames={['native.zip']} />);
    expect(screen.getByLabelText('unitId')).toHaveValue('');
    expect(call).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'load' })).toBeDisabled();
  });
  it('persists the new operation before a lost plan response and retries identical revision pins', async () => {
    render(<SourcePlacementPanel />);
    await loadUnit();
    let saved = '';
    call.mockImplementationOnce(async (_method, _path, body) => {
      saved = JSON.parse(localStorage.getItem(PLACEMENT_CONTEXT_KEY)!).operation;
      expect(saved).toBe(body!.operation_id);
      throw { code: 'timeout', message: 'Plan response lost' };
    });
    fireEvent.click(screen.getByRole('button', { name: 'reviewPlan' }));
    await screen.findByText('Plan response lost');
    const request = call.mock.calls[1][2]!;
    call.mockResolvedValueOnce({ ...operation, plan: { ...operation.plan, operation_id: saved } });
    fireEvent.click(screen.getByRole('button', { name: 'retryPlan' }));
    await screen.findByText(saved);
    expect(call.mock.calls[2]).toEqual(['POST', '/plans', request, 'LIVE']);
    expect(call.mock.calls[1][2]).toMatchObject({
      expected_revision: unit.revision,
      member_revision: unit.member_revision,
      content_version: unit.content_version,
    });
  });
  it('reloads backend records and recovers the same incomplete operation before showing its receipt', async () => {
    vi.stubEnv('VITE_PROBATA_SOURCES_URL', 'https://sources.example/sources');
    localStorage.setItem(
      PLACEMENT_CONTEXT_KEY,
      JSON.stringify({
        unit: unit.unit_id,
        operation: operation.plan.operation_id,
        mode: 'LIVE',
        receipt,
      }),
    );
    call
      .mockResolvedValueOnce(unit)
      .mockResolvedValueOnce({ ...operation, state: 'incomplete', members: [receipt.members[0]] });
    render(<SourcePlacementPanel />);
    await screen.findByText(operation.plan.operation_id);
    expect(screen.queryByText('completedReceipt')).not.toBeInTheDocument();
    call
      .mockResolvedValueOnce(completed)
      .mockResolvedValueOnce(unit)
      .mockResolvedValueOnce(completed)
      .mockResolvedValueOnce(receipt);
    fireEvent.click(screen.getByRole('button', { name: 'recover' }));
    await screen.findByText('completedReceipt');
    expect(call.mock.calls[2]).toEqual([
      'POST',
      `/operations/${operation.plan.operation_id}/recover`,
      {},
      'LIVE',
    ]);
    expect(call.mock.calls[5]).toEqual(['GET', `/receipts/${receipt.receipt_id}`, null, 'LIVE']);
    expect(screen.getByRole('link', { name: 'continueSources' })).toHaveAttribute(
      'href',
      `https://sources.example/sources?unit=${unit.unit_id}&operation=${operation.plan.operation_id}&mode=LIVE`,
    );
    expect(
      call.mock.calls.some(([method, path]) => method === 'POST' && path === '/admission'),
    ).toBe(false);
  });
  it('keeps the last completed receipt visible with refresh-needed status during an outage', async () => {
    localStorage.setItem(
      PLACEMENT_CONTEXT_KEY,
      JSON.stringify({ unit: unit.unit_id, operation: operation.plan.operation_id, mode: 'LIVE' }),
    );
    call
      .mockResolvedValueOnce(unit)
      .mockResolvedValueOnce(completed)
      .mockResolvedValueOnce(receipt);
    render(<SourcePlacementPanel />);
    await screen.findByText('completedReceipt');
    call.mockRejectedValueOnce({
      code: 'unavailable',
      message: 'Catalog reader unavailable',
      action: 'Retry this operation after recovery',
    });
    fireEvent.click(screen.getByRole('button', { name: 'refresh' }));
    await screen.findByText('Catalog reader unavailable');
    expect(screen.getByText('lastReceipt')).toBeInTheDocument();
    expect(screen.getByText(receipt.receipt_id)).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem(PLACEMENT_CONTEXT_KEY)!).operation).toBe(
      operation.plan.operation_id,
    );
  });
  it('keeps a reviewed operation after a lost execution response and requires a fresh read before resume', async () => {
    localStorage.setItem(
      PLACEMENT_CONTEXT_KEY,
      JSON.stringify({ unit: unit.unit_id, operation: operation.plan.operation_id, mode: 'LIVE' }),
    );
    call.mockResolvedValueOnce(unit).mockResolvedValueOnce(operation);
    render(<SourcePlacementPanel />);
    await screen.findByText(operation.plan.operation_id);
    call.mockRejectedValueOnce({ code: 'timeout', message: 'Execution response lost' });
    fireEvent.click(screen.getByRole('button', { name: 'execute' }));
    await screen.findByText('Execution response lost');
    expect(call).toHaveBeenCalledTimes(3);
    expect(call.mock.calls[2]).toEqual([
      'POST',
      `/operations/${operation.plan.operation_id}/execute`,
      {},
      'LIVE',
    ]);
    expect(screen.getByRole('button', { name: 'recover' })).toBeDisabled();
    expect(JSON.parse(localStorage.getItem(PLACEMENT_CONTEXT_KEY)!).operation).toBe(
      operation.plan.operation_id,
    );
  });
  it('fails on a partial receipt and never displays completion from moved counts or missing members', async () => {
    localStorage.setItem(
      PLACEMENT_CONTEXT_KEY,
      JSON.stringify({ unit: unit.unit_id, operation: operation.plan.operation_id, mode: 'LIVE' }),
    );
    call
      .mockResolvedValueOnce(unit)
      .mockResolvedValueOnce(completed)
      .mockResolvedValueOnce({ ...receipt, members: receipt.members.slice(0, 1) });
    render(<SourcePlacementPanel />);
    await screen.findByRole('alert');
    expect(screen.queryByText('completedReceipt')).not.toBeInTheDocument();
  });
  it('allows development reads but disables canonical declaration, plan and recovery actions', async () => {
    localStorage.setItem(
      PLACEMENT_CONTEXT_KEY,
      JSON.stringify({ unit: unit.unit_id, operation: operation.plan.operation_id, mode: 'DEV' }),
    );
    call.mockResolvedValueOnce(unit).mockResolvedValueOnce(operation);
    render(<SourcePlacementPanel />);
    await screen.findByText(operation.plan.operation_id);
    expect(call.mock.calls[0][3]).toBe('DEV');
    expect(screen.getByRole('button', { name: 'recover' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'execute' })).toBeDisabled();
  });
  it('saves category/boundary with CAS and never replaces native membership or starts a workflow', async () => {
    render(<SourcePlacementPanel />);
    await loadUnit();
    fireEvent.change(screen.getByLabelText('category'), { target: { value: 'documents' } });
    fireEvent.change(screen.getByLabelText('reason'), {
      target: { value: 'Owner classification correction' },
    });
    call.mockResolvedValueOnce({ ...unit, revision: 4, category: 'documents' });
    fireEvent.click(screen.getByRole('button', { name: 'save' }));
    await waitFor(() => expect(call).toHaveBeenCalledTimes(2));
    expect(call.mock.calls[1]).toEqual([
      'PATCH',
      `/units/${unit.unit_id}`,
      {
        unit_id: unit.unit_id,
        expected_revision: 3,
        boundary: 'atomic-package',
        category: 'documents',
        package_format: 'native-zip-set',
        decision_ref: 'Owner classification correction',
      },
      'LIVE',
    ]);
  });
});
