import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  PLACEMENT_CONTEXT_KEY,
  SOURCE_CATEGORIES,
  parsePlacementOperation,
  parsePlacementReceipt,
  parsePlacementUnit,
  placementFailure,
  placementRequest,
  readPlacementContext,
  sourcesPlacementUrl,
  validPlacementId,
  type PlacementBlocker,
  type PlacementContext,
  type PlacementOperation,
  type PlacementReceipt,
  type PlacementUnit,
} from '@/lib/intake-placement';

const buttonClass =
  'border-xp-border hover:bg-xp-surface-light focus-visible:ring-xp-blue min-h-10 rounded border px-3 py-2 text-xs font-medium focus-visible:outline-none focus-visible:ring-2 disabled:cursor-wait disabled:opacity-50';
const fieldClass =
  'bg-xp-bg border-xp-border focus-visible:ring-xp-blue min-h-10 w-full rounded border px-2 py-2 text-xs focus-visible:outline-none focus-visible:ring-2';

/** Prepare a cataloged unit and resume permanent placement from Intake's native metadata surface.
 * Inputs: highlighted file names for context, never inferred identity. Output: catalog facts,
 * exact plan/member progress and backend receipt. Effects: explicit shared placement calls and
 * navigation-ID storage only; local originals and local organizer commands remain independent.
 */
const SourcePlacementPanel = ({ selectedNames = [] }: { selectedNames?: string[] }) => {
  const { t } = useTranslation();
  const [initial] = useState<PlacementContext>(() => {
    try {
      return readPlacementContext(localStorage);
    } catch {
      return { unit: '', operation: '', mode: 'LIVE' };
    }
  });
  const [context, setContext] = useState<PlacementContext>(initial);
  const [unitInput, setUnitInput] = useState(initial.unit);
  const [operationInput, setOperationInput] = useState(initial.operation);
  const [unit, setUnit] = useState<PlacementUnit | null>(null);
  const [operation, setOperation] = useState<PlacementOperation | null>(null);
  const [receipt, setReceipt] = useState<PlacementReceipt | null>(null);
  const [boundary, setBoundary] = useState<PlacementUnit['boundary']>('independent');
  const [category, setCategory] = useState('documents');
  const [format, setFormat] = useState('');
  const [decision, setDecision] = useState('');
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<PlacementBlocker | null>(null);
  const [fresh, setFresh] = useState(false);
  const generation = useRef(0);
  const pendingPlan = useRef<Record<string, unknown> | null>(null);

  /** Persist navigation identifiers before dispatch so an interrupted response can be recovered.
   * Input: selected IDs/mode. Output: state. Effects: bounded browser storage only, no authority.
   */
  const remember = useCallback((value: PlacementContext) => {
    setContext(value);
    setUnitInput(value.unit);
    setOperationInput(value.operation);
    try {
      localStorage.setItem(PLACEMENT_CONTEXT_KEY, JSON.stringify(value));
    } catch {
      /* Backend authority survives unavailable browser storage. */
    }
  }, []);

  /** Reflect a freshly read unit in the independent declaration controls.
   * Input: validated unit. Output: UI state. Effects: state only; member map is not reconstructed.
   */
  const reflect = useCallback((value: PlacementUnit) => {
    setUnit(value);
    setBoundary(value.boundary);
    setCategory(value.category);
    setFormat(value.package_format ?? '');
  }, []);

  /** Read authoritative unit, operation and completed receipt without starting any placement work.
   * Input: explicit IDs/mode. Output: correlated records. Effects: bounded read requests only.
   */
  const refresh = useCallback(
    async (value: PlacementContext, sequence: number) => {
      if (
        !validPlacementId(value.unit) ||
        (value.operation && !validPlacementId(value.operation))
      ) {
        throw new Error('Enter valid existing unit and operation IDs.');
      }
      const current = parsePlacementUnit(
        await placementRequest('GET', `/units/${value.unit}`, null, value.mode),
        value.unit,
      );
      let progress: PlacementOperation | null = null;
      let proof: PlacementReceipt | null = null;
      if (value.operation) {
        progress = parsePlacementOperation(
          await placementRequest('GET', `/operations/${value.operation}`, null, value.mode),
          value.unit,
          value.operation,
        );
        if (progress.receipt_id) {
          proof = parsePlacementReceipt(
            await placementRequest('GET', `/receipts/${progress.receipt_id}`, null, value.mode),
            progress,
          );
        }
      }
      if (generation.current !== sequence) return;
      reflect(current);
      setOperation(progress);
      setReceipt(proof);
      setFresh(true);
    },
    [reflect],
  );

  /** Run a single deliberate action and retain exact operation context on error or outage.
   * Input: effect callback. Output: current status/error. Effects: callback only; no retry or fallback.
   */
  const act = async (work: (sequence: number) => Promise<void>) => {
    const sequence = ++generation.current;
    setBusy(true);
    setFailure(null);
    setFresh(false);
    try {
      await work(sequence);
    } catch (error) {
      if (generation.current === sequence) setFailure(placementFailure(error));
    } finally {
      if (generation.current === sequence) setBusy(false);
    }
  };

  useEffect(() => {
    if (!initial.unit) {
      return () => {
        generation.current += 1;
      };
    }
    const sequence = ++generation.current;
    setBusy(true);
    void refresh(initial, sequence)
      .catch((error) => {
        if (generation.current === sequence) setFailure(placementFailure(error));
      })
      .finally(() => {
        if (generation.current === sequence) setBusy(false);
      });
    return () => {
      generation.current += 1;
    };
  }, [initial, refresh]);

  /** Load explicitly selected existing identifiers without inventing a mapping for highlighted files.
   * Inputs: form IDs/mode. Output: fresh records. Effects: read requests plus ID context only.
   */
  const load = async () => {
    const value = { ...context, unit: unitInput.trim(), operation: operationInput.trim() };
    if (!validPlacementId(value.unit) || (value.operation && !validPlacementId(value.operation))) {
      setFailure(placementFailure(new Error(t('intakePlacement.invalidIds'))));
      return;
    }
    pendingPlan.current = null;
    setUnit(null);
    setOperation(null);
    setReceipt(null);
    remember(value);
    await act((sequence) => refresh(value, sequence));
  };

  /** Save independent boundary/category declarations with the current optimistic revision.
   * Input: explicit reason and controls. Output: refreshed unit. Effects: one CAS edit; no relocation.
   */
  const save = async () => {
    if (!unit || !decision.trim()) return;
    await act(async (sequence) => {
      const value = parsePlacementUnit(
        await placementRequest(
          'PATCH',
          `/units/${unit.unit_id}`,
          {
            unit_id: unit.unit_id,
            expected_revision: unit.revision,
            boundary,
            category,
            package_format: format.trim(),
            decision_ref: decision.trim(),
          },
          context.mode,
        ),
        context.unit,
      );
      if (generation.current !== sequence) return;
      reflect(value);
      setReceipt(null);
      setFresh(true);
      pendingPlan.current = null;
    });
  };

  /** Create or retry one immutable plan using a persisted operation ID and exact current revision pins.
   * Input: freshly loaded unit. Output: plan journal. Effects: metadata plan request only, never execution.
   */
  const plan = async () => {
    if (!unit) return;
    const request = pendingPlan.current ?? {
      unit_id: unit.unit_id,
      content_version: unit.content_version,
      member_revision: unit.member_revision,
      expected_revision: unit.revision,
      operation_id: `intake-${crypto.randomUUID()}`,
    };
    pendingPlan.current = request;
    const value = { ...context, operation: String(request.operation_id) };
    remember(value);
    await act(async (sequence) => {
      const progress = parsePlacementOperation(
        await placementRequest('POST', '/plans', request, value.mode),
        value.unit,
        value.operation,
      );
      if (generation.current !== sequence) return;
      setOperation(progress);
      setReceipt(null);
      setFresh(true);
    });
  };

  /** Dispatch the already reviewed operation once, then independently refresh its journal and receipt.
   * Input: execute/recover action. Output: latest progress. Effects: explicit workflow request, no recopy inference.
   */
  const run = async (action: 'execute' | 'recover') => {
    if (!operation || operation.plan.operation_id !== context.operation) return;
    await act(async (sequence) => {
      parsePlacementOperation(
        await placementRequest(
          'POST',
          `/operations/${context.operation}/${action}`,
          {},
          context.mode,
        ),
        context.unit,
        context.operation,
      );
      await refresh(context, sequence);
    });
  };

  const sourcesUrl = sourcesPlacementUrl(import.meta.env.VITE_PROBATA_SOURCES_URL, context);
  const writeDisabled =
    busy ||
    context.mode === 'DEV' ||
    unitInput.trim() !== context.unit ||
    operationInput.trim() !== context.operation;
  const results = new Map(operation?.members.map((member) => [member.member_id, member]) ?? []);

  return (
    <section
      className="border-xp-border border-b px-3 py-3 text-xs"
      aria-label={t('intakePlacement.title')}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{t('intakePlacement.title')}</h3>
        <span className="text-xp-text-muted">{t('intakePlacement.originalsKept')}</span>
      </div>
      <p className="text-xp-text-muted mb-3">{t('intakePlacement.introduction')}</p>
      {selectedNames.length > 0 && (
        <p className="mb-2 break-words">
          {t('intakePlacement.highlighted', { names: selectedNames.join(', ') })}
        </p>
      )}
      <p className="text-xp-text-muted mb-3">{t('intakePlacement.explicitIdentity')}</p>
      <div className="space-y-2">
        <label className="block">
          {t('intakePlacement.unitId')}
          <input
            className={fieldClass}
            value={unitInput}
            disabled={busy}
            onChange={(event) => setUnitInput(event.target.value)}
          />
        </label>
        <label className="block">
          {t('intakePlacement.operationId')}
          <input
            className={fieldClass}
            value={operationInput}
            disabled={busy}
            onChange={(event) => setOperationInput(event.target.value)}
          />
        </label>
        <label className="block">
          {t('intakePlacement.mode')}
          <select
            className={fieldClass}
            value={context.mode}
            disabled={busy}
            onChange={(event) => {
              const value = {
                ...context,
                mode: event.target.value === 'DEV' ? ('DEV' as const) : ('LIVE' as const),
              };
              remember(value);
              setUnit(null);
              setOperation(null);
              setReceipt(null);
              setFresh(false);
              pendingPlan.current = null;
            }}
          >
            <option value="LIVE">{t('intakePlacement.live')}</option>
            <option value="DEV">{t('intakePlacement.readOnly')}</option>
          </select>
        </label>
        <button
          className={buttonClass}
          type="button"
          disabled={busy || !unitInput.trim()}
          onClick={() => void load()}
        >
          {t('intakePlacement.load')}
        </button>
        {context.unit && (
          <button
            className={`${buttonClass} ml-2`}
            type="button"
            disabled={busy}
            onClick={() => void act((sequence) => refresh(context, sequence))}
          >
            {t('intakePlacement.refresh')}
          </button>
        )}
      </div>
      {busy && (
        <p className="text-xp-text-muted mt-3" role="status">
          {t('intakePlacement.loading')}
        </p>
      )}
      {failure && (
        <div className="border-xp-border mt-3 rounded border p-2" role="alert">
          <p className="font-medium">{failure.message}</p>
          <p className="text-xp-text-muted mt-1">{failure.action}</p>
          {failure.member_id && (
            <p className="mt-1 break-all">
              {t('intakePlacement.memberId', { id: failure.member_id })}
            </p>
          )}
        </div>
      )}
      {unit && (
        <div className="mt-4 space-y-3">
          <div>
            <p className="font-semibold">{unit.unit_slug}</p>
            <p className="text-xp-text-muted break-all">{unit.identity_ref}</p>
            <p className="text-xp-text-muted">
              {t('intakePlacement.revisions', {
                unit: unit.revision,
                members: unit.member_revision,
              })}
            </p>
          </div>
          <fieldset disabled={writeDisabled} className="space-y-2">
            <legend className="mb-2 font-semibold">{t('intakePlacement.declarations')}</legend>
            <label className="block">
              {t('intakePlacement.boundary')}
              <select
                className={fieldClass}
                value={boundary}
                onChange={(event) => setBoundary(event.target.value as PlacementUnit['boundary'])}
              >
                <option value="independent">{t('intakePlacement.independent')}</option>
                <option value="atomic-package">{t('intakePlacement.atomicPackage')}</option>
              </select>
            </label>
            <label className="block">
              {t('intakePlacement.category')}
              <select
                className={fieldClass}
                value={category}
                onChange={(event) => setCategory(event.target.value)}
              >
                {SOURCE_CATEGORIES.map((value) => (
                  <option key={value} value={value}>
                    {t(`intakePlacement.categories.${value}`)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              {t('intakePlacement.format')}
              <input
                className={fieldClass}
                value={format}
                onChange={(event) => setFormat(event.target.value)}
              />
            </label>
            <label className="block">
              {t('intakePlacement.reason')}
              <input
                className={fieldClass}
                value={decision}
                onChange={(event) => setDecision(event.target.value)}
              />
            </label>
            <button
              className={buttonClass}
              type="button"
              disabled={writeDisabled || !decision.trim() || !fresh}
              onClick={() => void save()}
            >
              {t('intakePlacement.save')}
            </button>
          </fieldset>
          <div>
            <h4 className="mb-2 font-semibold">{t('intakePlacement.members')}</h4>
            <ul className="space-y-2">
              {unit.members.map((member) => (
                <li className="border-xp-border border-l-2 pl-2" key={member.member_id}>
                  <p className="break-all font-medium">{member.native_path}</p>
                  <p className="text-xp-text-muted">
                    {member.required
                      ? t('intakePlacement.required')
                      : t('intakePlacement.optional')}{' '}
                    · {member.sha256 ? t('intakePlacement.received') : t('intakePlacement.missing')}
                  </p>
                </li>
              ))}
            </ul>
          </div>
          {!operation && (
            <button
              className={buttonClass}
              type="button"
              disabled={
                writeDisabled || !unit.identity_verified || (!fresh && !pendingPlan.current)
              }
              onClick={() => void plan()}
            >
              {pendingPlan.current
                ? t('intakePlacement.retryPlan')
                : t('intakePlacement.reviewPlan')}
            </button>
          )}
        </div>
      )}
      {operation && (
        <div className="mt-4 space-y-3">
          <div>
            <h4 className="text-sm font-semibold">{t('intakePlacement.plan')}</h4>
            <p className="text-xp-text-muted break-all">{operation.plan.operation_id}</p>
            <p className="mt-1 break-all">
              {operation.plan.home.bucket}/{operation.plan.home.key}
            </p>
            <p className="text-xp-text-muted mt-1">
              {t('intakePlacement.state', { state: operation.state, attempts: operation.attempts })}
            </p>
          </div>
          <ul className="space-y-2">
            {operation.plan.members.map(({ member, destination, retain }) => {
              let statusKey = retain ? 'verifyExisting' : 'copyAndVerify';
              if (results.get(member.member_id)?.verified) {
                statusKey = 'verified';
              }
              return (
                <li key={member.member_id} className="border-xp-border rounded border p-2">
                  <p className="break-all font-medium">{member.native_path}</p>
                  <p className="text-xp-text-muted break-all">
                    {destination.bucket}/{destination.key}
                  </p>
                  <p className="mt-1">{t(`intakePlacement.${statusKey}`)}</p>
                </li>
              );
            })}
          </ul>
          {operation.blocker && (
            <div role="status">
              <p className="font-medium">{operation.blocker.message}</p>
              <p className="text-xp-text-muted">{operation.blocker.action}</p>
            </div>
          )}
          {!receipt && (
            <div className="flex flex-wrap gap-2">
              <button
                className={buttonClass}
                type="button"
                disabled={writeDisabled || !fresh || operation.state !== 'planned'}
                onClick={() => void run('execute')}
              >
                {t('intakePlacement.execute')}
              </button>
              <button
                className={buttonClass}
                type="button"
                disabled={writeDisabled || !fresh}
                onClick={() => void run('recover')}
              >
                {t('intakePlacement.recover')}
              </button>
            </div>
          )}
        </div>
      )}
      {receipt && (
        <div className="border-xp-border mt-4 rounded border p-3" role="status">
          <h4 className="font-semibold">
            {fresh ? t('intakePlacement.completedReceipt') : t('intakePlacement.lastReceipt')}
          </h4>
          <p className="mt-1 break-all">{receipt.receipt_id}</p>
          <p className="text-xp-text-muted mt-1">{t('intakePlacement.processingSeparate')}</p>
        </div>
      )}
      {context.unit && (
        <div className="mt-4">
          {sourcesUrl ? (
            <a
              href={sourcesUrl}
              target="_blank"
              rel="noreferrer"
              className="text-xp-blue inline-flex min-h-10 items-center underline"
            >
              {t('intakePlacement.continueSources')}
            </a>
          ) : (
            <p className="text-xp-text-muted">{t('intakePlacement.sourcesUnavailable')}</p>
          )}
        </div>
      )}
    </section>
  );
};

export default SourcePlacementPanel;
