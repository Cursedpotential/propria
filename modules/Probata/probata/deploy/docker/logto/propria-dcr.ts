import { ApplicationType, type Json } from '@logto/schemas';
import { generateStandardId } from '@logto/shared';
import type { Middleware } from 'koa';
import { errors, type AllClientMetadata } from 'oidc-provider';

import type { EnvSet } from '#src/env-set/index.js';
import { createApplicationQueries } from '#src/queries/application.js';
import { generateInternalSecret } from '#src/routes/applications/application-secret.js';
import type Queries from '#src/tenants/Queries.js';

export const dcrPath = '/reg';

const issuer = process.env.PROPRIA_DCR_ISSUER;
const mcpOrigin = URL.parse(process.env.PROPRIA_DCR_MCP_ORIGIN ?? '');
const registeredAppDescription = 'Automatically registered MCP OAuth client';
const grantTypes = ['authorization_code', 'refresh_token'] as const;
const responseTypes = ['code'] as const;
const allowedUserScopes = new Set(['profile', 'email']);
const hostedCallbacks = new Set([
  'https://chatgpt.com/connector_platform_oauth_redirect',
  'https://claude.ai/api/mcp/auth_callback',
  'https://claude.com/api/mcp/auth_callback',
]);

export const dcrEnabled = (envSet: EnvSet) =>
  Boolean(issuer && mcpOrigin?.protocol === 'https:' && envSet.oidc.issuer === issuer);

export const dcrRegistration = (envSet: EnvSet) => ({
  enabled: dcrEnabled(envSet),
  initialAccessToken: false as const,
  issueRegistrationAccessToken: false,
  idFactory: () => generateStandardId(),
});

function isAllowedCallback(value: unknown): value is string {
  if (typeof value !== 'string' || value.length > 512) {
    return false;
  }

  if (hostedCallbacks.has(value)) {
    return true;
  }

  return /^http:\/\/(127\.0\.0\.1|localhost|\[::1\]):[1-9][0-9]{0,4}\/[a-zA-Z0-9/_-]+$/.test(value)
    && URL.canParse(value);
}

const invalidMetadata = (description: string) => new errors.InvalidClientMetadata(description);

function normalizeRegistration(body: unknown): Json {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    throw invalidMetadata('Provide a JSON client metadata object.');
  }

  const request = body as Record<string, unknown>;
  const redirects = request.redirect_uris;
  if (!Array.isArray(redirects) || redirects.length < 1 || redirects.length > 5
      || !redirects.every(isAllowedCallback)) {
    throw new errors.InvalidRedirectUri('Use a supported MCP client callback URI.');
  }

  if (request.token_endpoint_auth_method !== undefined
      && request.token_endpoint_auth_method !== 'none') {
    throw invalidMetadata('MCP dynamic registration accepts public OAuth clients.');
  }

  if (request.grant_types !== undefined && (!Array.isArray(request.grant_types)
      || !request.grant_types.includes('authorization_code')
      || !request.grant_types.every((grant) => grantTypes.some((supported) => grant === supported)))) {
    throw invalidMetadata('Register with authorization_code and optional refresh_token.');
  }

  if (request.response_types !== undefined && (!Array.isArray(request.response_types)
      || request.response_types.length !== 1 || request.response_types[0] !== 'code')) {
    throw invalidMetadata('Register with the code response type.');
  }

  const name = request.client_name;
  if (name !== undefined && (typeof name !== 'string' || name.length > 100
      || /[\u0000-\u001f\u007f]/u.test(name) || !name.trim())) {
    throw invalidMetadata('Provide a valid client name of up to 100 characters.');
  }

  // Only forward fields this policy controls. In particular, never pass URL
  // metadata that the provider could fetch before it persists the client.
  return {
    client_name: typeof name === 'string' ? name.trim() : 'MCP client',
    redirect_uris: [...new Set(redirects as string[])],
    application_type: 'native',
    token_endpoint_auth_method: 'none',
    grant_types: [...grantTypes],
    response_types: [...responseTypes],
  };
}

export function createDcrMiddleware(envSet: EnvSet): Middleware {
  const attempts = new Map<string, number>();
  let windowStart = Date.now();
  let total = 0;

  return async (ctx, next) => {
    if (!dcrEnabled(envSet) || ctx.method !== 'POST' || ctx.path !== dcrPath) {
      return next();
    }

    ctx.set('Cache-Control', 'no-store');
    if (!ctx.is('application/json')) {
      throw new errors.InvalidRequest('Use application/json for OAuth client metadata.');
    }

    if (Date.now() - windowStart >= 60_000) {
      attempts.clear();
      windowStart = Date.now();
      total = 0;
    }

    const count = attempts.get(ctx.ip) ?? 0;
    if (count >= 20 || total >= 120) {
      ctx.status = 429;
      ctx.set('Retry-After', String(Math.ceil((60_000 - (Date.now() - windowStart)) / 1000)));
      ctx.body = { error: 'temporarily_unavailable' };
      return;
    }

    attempts.set(ctx.ip, count + 1);
    total++;
    ctx.request.body = normalizeRegistration(ctx.request.body);
    return next();
  };
}

export async function persistRegisteredClient(queries: Queries, id: string, properties: unknown) {
  const client = properties as AllClientMetadata;
  if (!mcpOrigin || client.client_id !== id || !client.client_name || client.application_type !== 'native'
      || client.token_endpoint_auth_method !== 'none' || !client.redirect_uris?.length
      || !client.redirect_uris.every(isAllowedCallback)) {
    throw invalidMetadata('MCP registration metadata did not pass validation.');
  }

  const [userScopes, permittedScopes] = await Promise.all([
    queries.cimd.userScopes.findAll(),
    queries.cimd.resourceScopes.findAll(),
  ]);
  const { client_name: name, redirect_uris: redirects } = client;
  const resources = await Promise.all([...new Set(permittedScopes.map((scope) => scope.resourceId))]
    .map(async (id) => queries.resources.findResourceById(id)));
  const resourceIds = new Set(resources.filter(({ indicator }) => {
    const url = URL.parse(indicator);
    return url?.protocol === mcpOrigin.protocol && url.port === mcpOrigin.port
      && (url.hostname === mcpOrigin.hostname || url.hostname.endsWith(`.${mcpOrigin.hostname}`));
  }).map(({ id }) => id));
  const resourceScopes = permittedScopes.filter(({ resourceId }) => resourceIds.has(resourceId));

  await queries.pool.transaction(async (transaction) => {
    const applications = createApplicationQueries(transaction);
    await applications.insertApplication({
      id,
      secret: generateInternalSecret(),
      name,
      description: registeredAppDescription,
      type: ApplicationType.Native,
      isThirdParty: true,
      oidcClientMetadata: { redirectUris: redirects, postLogoutRedirectUris: [] },
    });
    if (resourceScopes.length > 0) {
      await applications.userConsentResourceScopes.insert(...resourceScopes.map(({ id: scopeId }) => (
        { applicationId: id, scopeId }
      )));
    }
    for (const userScope of userScopes.filter((scope) => allowedUserScopes.has(scope))) {
      await applications.userConsentUserScopes.insert({ applicationId: id, userScope });
    }
  });
}
