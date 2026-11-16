/** Validate untouched patched-HTTP responses using the byte-exact installed-client SDK fixture. */
import { readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
const [fixturePath, inputPath, outputPath] = process.argv.slice(2);
if (!fixturePath || !inputPath || !outputPath) throw new Error('Supply private validator, HTTP capture, and result paths');
const { validateResourceMetadata, assertFixtureIntegrity, provenance } = await import(pathToFileURL(fixturePath).href);
assertFixtureIntegrity();
const capture = JSON.parse(await readFile(inputPath, 'utf8'));
if (capture.mode !== 'actual-patched-http-challenge-follow') throw new Error('Not an actual patched HTTP capture');
let passed = 0;
const failures = [];
for (const response of capture.results) {
  try {
    if ('metadataHidden' in response) {
      if (!response.metadataHidden) throw new Error('Restricted or nonexistent metadata became visible');
    } else if ('rootUnchanged' in response) {
      if (!response.rootUnchanged) throw new Error('Root behavior changed');
    } else {
      if (response.error || response.status !== 401 || response.metadataStatus !== 200) throw new Error(response.error || 'Unexpected HTTP status');
      const advertised = /resource_metadata="([^"]+)"/.exec(response.actualChallenge)?.[1];
      if (advertised !== response.actualMetadataUrl) throw new Error('Captured discovery target differs from actual challenge');
      await validateResourceMetadata(response.endpoint, response.metadata);
    }
    passed++;
  } catch (error) { failures.push({ endpoint: response.endpoint, label: response.label, error: error.message }); }
}
const report = { mode: capture.mode, aliases: capture.aliases, canonicalPaths: capture.canonicalPaths,
  passed, failed: failures.length, failures, provenance, policyProof: capture.policyProof,
  responseValuesOverridden: false, browserOAuthTested: false };
await writeFile(outputPath, JSON.stringify(report, null, 2) + '\n', { mode: 0o600 });
console.log(JSON.stringify(report));
if (failures.length) process.exitCode = 1;
