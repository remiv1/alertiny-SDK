import assert from 'node:assert/strict';
import test from 'node:test';
import { AlertinyClient, AlertinyHTTPError, AlertinyNetworkError } from '../src/index.js';

const cases = [
  ['createMail', [{ sender: 'a@example.com' }], 'POST', '/api/v1/mails/'],
  ['listMails', [], 'GET', '/api/v1/mails/'],
  ['getMail', ['a/b'], 'GET', '/api/v1/mails/a%2Fb'],
  ['retryMail', ['a/b'], 'POST', '/api/v1/mails/a%2Fb/retry'],
  ['processMail', ['a/b'], 'PUT', '/api/v1/mails/send/a%2Fb'],
];

for (const [method, args, verb, path] of cases) {
  test(`${method} transmet la requête attendue`, async () => {
    const calls = [];
    const client = new AlertinyClient('https://example.com', 'secret-token', {
      fetch: async (url, options) => {
        calls.push([url, options]);
        return { ok: true, status: 200, text: async () => '{"status":"pending"}' };
      },
    });
    assert.equal((await client[method](...args)).status, 'pending');
    assert.equal(calls.length, 1);
    assert.equal(calls[0][0], 'https://example.com' + path);
    assert.equal(calls[0][1].method, verb);
    assert.equal(calls[0][1].headers.Authorization, 'Bearer secret-token');
    assert.equal(calls[0][1].redirect, 'manual');
    if (method === 'createMail') assert.deepEqual(JSON.parse(calls[0][1].body), args[0]);
  });
}

for (const status of [301, 401, 404, 409, 422, 500, 503]) {
  test(`erreur HTTP ${status} sans fuite du jeton`, async () => {
    const client = new AlertinyClient('https://example.com', 'secret-token', {
      fetch: async () => ({ ok: false, status, text: async () =>
        JSON.stringify({ detail: [{ msg: 'secret-token invalid' }] }) }),
    });
    await assert.rejects(client.listMails(), error => {
      assert.ok(error instanceof AlertinyHTTPError);
      assert.equal(error.status, status);
      assert.deepEqual(error.detail, [{ msg: '[REDACTED] invalid' }]);
      assert.ok(!error.message.includes('secret-token'));
      return true;
    });
  });
}

test('délai expiré sans fuite du jeton ni nouvel essai', async () => {
  let calls = 0;
  const client = new AlertinyClient('https://example.com', 'secret-token', {
    timeoutMs: 1,
    fetch: async (_url, { signal }) => {
      calls += 1;
      return new Promise((_resolve, reject) => {
        signal.addEventListener('abort', () => reject(new Error('secret-token')));
      });
    },
  });
  await assert.rejects(client.listMails(), error => {
    assert.ok(error instanceof AlertinyNetworkError);
    assert.ok(!error.message.includes('secret-token'));
    return true;
  });
  assert.equal(calls, 1);
});

test('erreur réseau sans fuite du jeton ni nouvel essai', async () => {
  let calls = 0;
  const client = new AlertinyClient('https://example.com', 'secret-token', {
    fetch: async () => { calls += 1; throw new Error('secret-token'); },
  });
  await assert.rejects(client.listMails(), error => {
    assert.ok(error instanceof AlertinyNetworkError);
    assert.ok(!error.message.includes('secret-token'));
    return true;
  });
  assert.equal(calls, 1);
});

test('configuration non sûre rejetée', () => {
  assert.throws(() => new AlertinyClient('https://user:password@example.com', 'token'), TypeError);
  assert.throws(() => new AlertinyClient('https://example.com', 'bad\ntoken'), TypeError);
  assert.throws(() => new AlertinyClient('https://example.com', 'token', { timeoutMs: 0 }), TypeError);
});