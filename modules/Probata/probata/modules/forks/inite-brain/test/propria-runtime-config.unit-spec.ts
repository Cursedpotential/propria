import { applyStoredSettings, SETTINGS_ENV_ONLY } from '../src/common/platform-settings';
import { dbNameFor } from '../src/live/live-subscription.manager';

describe('Propria hosted runtime configuration', () => {
  it('routes live subscriptions to the explicit tenant prefix', () => {
    expect(dbNameFor('owner_identity', 'brain_tenant_')).toBe('brain_tenant_owner_identity');
    expect(() => dbNameFor('owner_identity', 'bad`prefix')).toThrow();
  });

  it('keeps routing and credentials deployment-owned', () => {
    for (const key of ['SURREALDB_SYSTEM_DATABASE', 'SURREALDB_TENANT_PREFIX', 'SURREALDB_AUTH_LEVEL', 'HOST']) {
      expect(SETTINGS_ENV_ONLY.has(key)).toBe(true);
    }
  });

  it('cannot turn a free hosted runtime into a paid provider through stored settings', () => {
    const env: NodeJS.ProcessEnv = {
      BRAIN_RUNTIME_PROFILE: 'propria-hosted-v1',
      OPENAI_CHAT_MODEL: 'nvidia/nemotron-3.5-super-vl:free',
    };
    applyStoredSettings(env, [
      { key: 'OPENAI_CHAT_MODEL', value: 'paid-model', secret: false },
      { key: 'OPENAI_FALLBACK_API_KEY', value: 'secret', secret: true },
      { key: 'ENTITY_JUDGE_MODEL', value: 'paid-judge', secret: false },
    ]);
    expect(env.OPENAI_CHAT_MODEL).toBe('nvidia/nemotron-3.5-super-vl:free');
    expect(env.OPENAI_FALLBACK_API_KEY).toBeUndefined();
    expect(env.ENTITY_JUDGE_MODEL).toBeUndefined();
  });
});
