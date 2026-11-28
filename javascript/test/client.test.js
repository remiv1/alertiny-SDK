import assert from 'node:assert/strict';
import test from 'node:test';
import {
  AlertinyClient, AlertinyHTTPError, AlertinyNetworkError, JinjaValue, MailRequest, Recipient,
} from '../src/index.js';

const cases = [
  ['createMail', [{ sender: 'a@example.com' }], 'POST', '/api/v1/mails/'],
  ['listMails', [], 'GET', '/api/v1/mails/'],
  ['getMail', ['a/b'], 'GET', '/api/v1/mails/a%2Fb'],
  ['retryMail', ['a/b'], 'POST', '/api/v1/mails/a%2Fb/retry'],
  ['processMail', ['a/b'], 'PUT', '/api/v1/mails/send/a%2Fb'],
  ['sendMail', [{ sender: 'a@example.com' }], 'POST', '/api/v1/mails/send'],
  ['getConfig', [], 'GET', '/api/v1/config'],
  ['listTemplates', [], 'GET', '/api/v1/config/templates'],
  ['getTemplate', ['a/b'], 'GET', '/api/v1/config/templates/a%2Fb'],
  ['getHealth', [], 'GET', '/health'],
];

test('les objets typés sont sérialisés pour la création et l’envoi', async () => {
  const requests = [];
  const client = new AlertinyClient('https://example.com', 'secret-token', {
    fetch: async (_url, options) => {
      requests.push(JSON.parse(options.body));
      return { ok: true, status: 202, text: async () => '{"status":"pending"}' };
    },
  });
  const payload = new MailRequest({
    sender: 'alerts@example.com', template: 'service_down',
    jinja_values: [new JinjaValue('service', 'API')], recipient: [new Recipient('ops@example.com')],
    subject: 'Sujet', attachments: ['invalid-attachment'],
  });
  await client.createMail(payload);
  await client.sendMail(payload);
  const expected = {
    sender: 'alerts@example.com', template: 'service_down',
    jinja_values: [{ key: 'service', value: 'API' }], recipient: [{ email: 'ops@example.com' }],
    subject: 'Sujet', attachments: ['invalid-attachment'],
  };
  assert.deepEqual(requests, [expected, expected]);
  const first = new MailRequest({ sender: 'a', template: 't', jinja_values: [], recipient: [] });
  const second = new MailRequest({ sender: 'a', template: 't', jinja_values: [], recipient: [] });
  assert.equal(first.subject, null);
  first.attachments.push('piece');
  assert.deepEqual(second.attachments, []);
});

for (const [method, args, verb, path] of cases) {
  test(`${method} transmet la requête attendue`, async () => {
    const calls = [];
    const client = new AlertinyClient('https://example.com/prefix', 'secret-token', {
      fetch: async (url, options) => {
        calls.push([url, options]);
        return { ok: true, status: 200, text: async () => '{"status":"pending"}' };
      },
    });
    assert.equal((await client[method](...args)).status, 'pending');
    assert.equal(calls.length, 1);
    assert.equal(calls[0][0], 'https://example.com/prefix' + path);
    assert.equal(calls[0][1].method, verb);
    assert.equal(calls[0][1].headers.Authorization, method === 'getHealth' ? undefined : 'Bearer secret-token');
    assert.equal(calls[0][1].redirect, 'manual');
    if (method === 'createMail' || method === 'sendMail') assert.deepEqual(JSON.parse(calls[0][1].body), args[0]);
  });
}

test('la liste des templates conserve le tableau JSON', async () => {
  const client = new AlertinyClient('https://example.com', 'secret-token', {
    fetch: async () => ({ ok: true, status: 200, text: async () => '[{"name":"service_down"}]' }),
  });
  assert.deepEqual(await client.listTemplates(), [{ name: 'service_down' }]);
});

test('création du brouillon et envoi direct conservent leurs réponses', async () => {
  const responses = [
    { id: '1', status: 'draft', subject: 'Sujet', html: '<p>Corps</p>' },
    { id: '2', status: 'pending' },
  ];
  const client = new AlertinyClient('https://example.com', 'secret-token', {
    fetch: async () => ({ ok: true, status: 202, text: async () => JSON.stringify(responses.shift()) }),
  });
  assert.deepEqual(await client.createMail({}), { id: '1', status: 'draft', subject: 'Sujet', html: '<p>Corps</p>' });
  assert.deepEqual(await client.sendMail({}), { id: '2', status: 'pending' });
});

test('parcours complet contre une API locale isolée', {
  skip: !process.env.ALERTINY_TEST_BASE_URL,
}, async () => {
  const client = new AlertinyClient(process.env.ALERTINY_TEST_BASE_URL, process.env.ALERTINY_TEST_TOKEN);
  assert.equal((await client.getHealth()).API, 'OK');
  assert.equal((await client.getConfig()).smtp.server, 'smtp.example.com');
  assert.ok((await client.listTemplates()).some(template => template.name === 'service_down'));
  assert.equal((await client.getTemplate('service_down')).name, 'service_down');
  const payload = new MailRequest({
    sender: 'alerts@example.com', template: 'service_down.html',
    jinja_values: [new JinjaValue('service', 'API'), new JinjaValue('hostname', 'host-01')],
    recipient: [new Recipient('ops@example.com')],
  });
  const draft = await client.createMail(payload);
  assert.equal(draft.status, 'draft');
  assert.equal(draft.subject, 'Service API indisponible');
  assert.ok(draft.html.includes('API'));
  assert.equal((await client.processMail(draft.id)).status, 'sent');
  assert.equal((await client.processMail(draft.id)).status, 'sent');
  assert.equal((await client.getMail(draft.id)).imap_uid, 3955);
  assert.ok((await client.listMails()).mails.some(mail => mail.id === draft.id));
  assert.equal((await client.sendMail(payload)).status, 'pending');
  await assert.rejects(client.createMail(new MailRequest({ ...payload, attachments: ['invalid'] })), error =>
    error instanceof AlertinyHTTPError && error.status === 422);
  await assert.rejects(client.getTemplate('absent'), error =>
    error instanceof AlertinyHTTPError && error.status === 404);
});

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