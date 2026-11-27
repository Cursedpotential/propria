/**
 * Follow public MCP challenges and validate PRM with an actual installed-client SDK fixture.
 * Run only on the VPS. Arguments: private validator fixture, alias JSON, output JSON,
 * and optional candidate challenge-map JSON. Candidate mode is explicitly not a live-fix proof.
 * No credentials, browser logins, token exchange, or access-policy changes occur.
 */
import { readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

const [fixturePath, aliasesPath, outputPath, candidatePath, registryPath] = process.argv.slice(2);
if (!fixturePath || !aliasesPath || !outputPath) throw new Error('Supply validator fixture, aliases, and output paths');
const { validateResourceMetadata, assertFixtureIntegrity, provenance } = await import(pathToFileURL(fixturePath).href);
assertFixtureIntegrity();
const aliases = JSON.parse(await readFile(aliasesPath, 'utf8'));
const candidate = candidatePath && candidatePath !== '-' ? JSON.parse(await readFile(candidatePath, 'utf8')) : null;
const origin = 'https://mcp.mitechconsult.com';
const issuer = 'https://login.mitechconsult.com/oidc';
const registeredIds = registryPath ? JSON.parse(await readFile(registryPath, 'utf8')) : [];
const canonical = [...new Set([...Object.values(aliases), ...registeredIds])].map(id => `${origin}/servers/${id}/mcp`);
const results = [];
const rootProbes = [];

async function probeRoot() {
  const response = await fetch(`${origin}/mcp`, { redirect: 'error', signal: AbortSignal.timeout(20000) });
  const row = { status: response.status, scopedMetadataAdvertised: /resource_metadata=/.test(response.headers.get('www-authenticate') || '') };
  await response.arrayBuffer();
  rootProbes.push(row);
}

async function probe(endpoint, header, label = 'normal') {
  const result = { endpoint, label, mode: candidate ? 'candidate-discovery-only' : 'live-challenge-follow' };
  try {
    const response = await fetch(endpoint, {
      headers: { Accept: 'application/json, text/event-stream', ...(header ? { 'X-MCP-Resource': header } : {}) },
      redirect: 'error', signal: AbortSignal.timeout(20000),
    });
    result.status = response.status;
    result.correlation = response.headers.get('x-correlation-id');
    const challenge = response.headers.get('www-authenticate') || '';
    const matched = /resource_metadata="([^"]+)"/.exec(challenge);
    await response.arrayBuffer();
    if (response.status !== 401 || !matched) throw new Error('Expected 401 with resource_metadata');
    result.actualChallengeMetadata = matched[1];
    const metadataUrl = candidate?.[endpoint] ?? matched[1];
    result.validatedMetadataUrl = metadataUrl;
    const metadataResponse = await fetch(metadataUrl, { redirect: 'error', signal: AbortSignal.timeout(20000) });
    if (!metadataResponse.ok) throw new Error(`Metadata HTTP ${metadataResponse.status}`);
    const metadata = await metadataResponse.json();
    result.resource = metadata.resource;
    if (JSON.stringify(metadata.authorization_servers) !== JSON.stringify([issuer])) {
      throw new Error('Authorization-server declaration changed');
    }
    await validateResourceMetadata(endpoint, metadata);
    result.passed = true;
  } catch (error) {
    result.passed = false;
    result.error = error.message;
  }
  results.push(result);
}

const cases = [...Object.keys(aliases), ...canonical];
for (let i = 0; i < cases.length; i += 4) await Promise.all(cases.slice(i, i + 4).map(url => probe(url)));

// Interleave aliases and direct paths. A request's identity must never leak into another.
const think = `${origin}/think/mcp`;
const surreal = `${origin}/surrealdb/mcp`;
const directThink = `${origin}/servers/${aliases[think]}/mcp`;
for (let round = 0; round < 3; round++) {
  await Promise.all([...[think, surreal, directThink].map(url => probe(url, undefined, `interleaved-${round}`)), probeRoot()]);
}
for (const url of [think, directThink]) {
  for (const forged of ['https://attacker.invalid/mcp', `${origin}/unknown/mcp`, surreal]) {
    await probe(url, forged, `forged-${forged}`);
  }
}

// The root endpoint has no server-scoped OAuth configuration. Preserve its existing
// 401 behavior; do not invent a root resource or alter audiences to fix an alias bug.
const rootResponse = await fetch(`${origin}/mcp`, { redirect: 'error', signal: AbortSignal.timeout(20000) });
const root = { endpoint: `${origin}/mcp`, status: rootResponse.status, scopedMetadataAdvertised: /resource_metadata=/.test(rootResponse.headers.get('www-authenticate') || '') };
await rootResponse.arrayBuffer();
await validateResourceMetadata(origin, { resource: origin });
const failed = results.filter(result => !result.passed);
const report = { mode: candidate ? 'candidate-discovery-only' : 'live-challenge-follow', provenance,
  aliases: Object.keys(aliases).length, canonicalPaths: canonical.length, passed: results.length - failed.length,
  failed: failed.length, root, interleavedRootProbes: rootProbes, rootIdenticalSdkValidationPassed: true, browserOAuthTested: false, results };
await writeFile(outputPath, JSON.stringify(report, null, 2) + '\n', { mode: 0o600 });
console.log(JSON.stringify({ mode: report.mode, aliases: report.aliases, canonicalPaths: report.canonicalPaths,
  passed: report.passed, failed: report.failed, root, failedEndpoints: failed.map(r => ({ endpoint: r.endpoint, label: r.label, error: r.error })), output: outputPath }));
if (failed.length || root.status !== 401 || rootProbes.some(r => r.status !== 401 || r.scopedMetadataAdvertised)) process.exitCode = 1;
