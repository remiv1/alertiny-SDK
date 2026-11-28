import assert from 'node:assert/strict';
import test from 'node:test';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { shouldPublish } = require('../../.github/scripts/npm-package-version.cjs');
const config = { name: '@remiv1/alertiny', version: '1.2.3', token: 'test-token' };

function response(status, metadata) {
  return { status, ok: status >= 200 && status < 300, json: async () => metadata };
}

test('consulte le registre npm authentifié et publie un nouveau paquet', async () => {
  const publish = await shouldPublish({
    ...config,
    fetchPackage: async (url, options) => {
      assert.equal(url, 'https://npm.pkg.github.com/%40remiv1%2Falertiny');
      assert.equal(options.headers.Authorization, ['Bearer', config.token].join(' '));
      assert.equal(options.redirect, 'error');
      return response(404);
    },
  });
  assert.equal(publish, true);
});

test('compare toutes les versions stables sans tenir compte des préversions', async () => {
  const fetchPackage = async () => response(200, {
    versions: { '1.2.2': {}, '1.2.3': {}, '1.10.0': {}, '99.0.0-beta.1': {} },
  });
  assert.equal(await shouldPublish({ ...config, version: '1.10.1', fetchPackage }), true);
  assert.equal(await shouldPublish({ ...config, version: '1.10.0', fetchPackage }), false);
  assert.equal(await shouldPublish({ ...config, fetchPackage }), false);
  assert.equal(await shouldPublish({
    ...config, fetchPackage: async () => response(200, { versions: { '2.0.0-beta.1': {} } }),
  }), true);
});

test('refuse les erreurs du registre et les réponses ou configurations invalides', async () => {
  await assert.rejects(shouldPublish({ ...config, fetchPackage: async () => response(403) }), /HTTP 403/);
  await assert.rejects(shouldPublish({ ...config, fetchPackage: async () => response(500) }), /HTTP 500/);
  await assert.rejects(shouldPublish({ ...config, fetchPackage: async () => response(200, {}) }), /inattendue/);
  await assert.rejects(shouldPublish({ ...config, token: '' }), /Configuration/);
  await assert.rejects(shouldPublish({ ...config, version: '1.2.3-beta' }), /Configuration/);
});
