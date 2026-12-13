import { copyFileSync, readFileSync, writeFileSync } from 'node:fs';

const core = 'packages/core';
const init = `${core}/src/oidc/init.ts`;
const adapter = `${core}/src/oidc/adapter.ts`;

function wireSource(filename, replacements) {
  let source = readFileSync(filename, 'utf8');
  for (const [before, after] of replacements) {
    if (source.split(before).length !== 2) {
      throw new Error(`Unsupported Logto source at ${filename}: ${before}`);
    }
    source = source.replace(before, after);
  }
  writeFileSync(filename, source);
}

copyFileSync('propria-dcr/propria-dcr.ts', `${core}/src/oidc/propria-dcr.ts`);

wireSource(init, [
  [
    "import postgresAdapter from '#src/oidc/adapter.js';",
    "import postgresAdapter from '#src/oidc/adapter.js';\n" +
      "import { createDcrMiddleware, dcrPath, dcrEnabled, dcrRegistration } from '#src/oidc/propria-dcr.js';",
  ],
  [
    '    features: {\n      userinfo:',
    '    features: {\n      registration: dcrRegistration(envSet),\n      userinfo:',
  ],
  [
    '        ctx.headers[\'content-type\'] = formUrlEncodedContentType;',
    "        if (!(dcrEnabled(envSet) && ctx.method === 'POST' && ctx.path === dcrPath)) {\n" +
      "          ctx.headers['content-type'] = formUrlEncodedContentType;\n" +
      '        }',
  ],
  [
    '  oidc.use(koaBodyEtag());',
    '  oidc.use(createDcrMiddleware(envSet));\n  oidc.use(koaBodyEtag());',
  ],
]);

wireSource(adapter, [
  [
    "import { shouldTreatAsCimdClient } from './cimd/index.js';",
    "import { shouldTreatAsCimdClient } from './cimd/index.js';\n" +
      "import { dcrEnabled, persistRegisteredClient, registeredClientMetadata } from './propria-dcr.js';",
  ],
  [
    '          return transpileClient(application, clientScopes);',
    '          return {\n' +
      '            ...transpileClient(application, clientScopes),\n' +
      '            ...(dcrEnabled(envSet) && registeredClientMetadata(application.description)),\n' +
      '          };',
  ],
  [
    '      upsert: reject,\n      find: async (id) => {',
    '      upsert: dcrEnabled(envSet)\n' +
      '        ? async (id, metadata) => persistRegisteredClient(queries, id, metadata)\n' +
      '        : reject,\n' +
      '      find: async (id) => {',
  ],
]);

// The base image already contains generated API docs. Rebuild only the core bundle
// against the dependencies and source shipped with that image.
writeFileSync(`${core}/tsup.propria.config.ts`,
  "import { config } from './tsup.config.js';\n" +
  'export default { ...config, clean: false, onSuccess: undefined };\n');
