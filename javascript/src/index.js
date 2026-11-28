export class AlertinyError extends Error {}

export class AlertinyHTTPError extends AlertinyError {
  constructor(status, detail) {
    super(`Alertiny HTTP ${status}`);
    this.name = 'AlertinyHTTPError';
    this.status = status;
    this.detail = detail;
  }
}

export class AlertinyNetworkError extends AlertinyError {
  constructor() {
    super('Alertiny request failed or returned invalid JSON');
    this.name = 'AlertinyNetworkError';
  }
}

export class Recipient {
  constructor(email) { this.email = email; }
}

export class JinjaValue {
  constructor(key, value) { this.key = key; this.value = value; }
}

export class MailRequest {
  constructor({ sender, template, jinja_values, recipient, subject = null, attachments = [] }) {
    this.sender = sender;
    this.template = template;
    this.jinja_values = jinja_values;
    this.recipient = recipient;
    this.subject = subject;
    this.attachments = attachments;
  }
}

function redact(value, token) {
  if (typeof value === 'string') return value.split(token).join('[REDACTED]');
  if (Array.isArray(value)) return value.map(item => redact(item, token));
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [
      redact(key, token), redact(item, token),
    ]));
  }
  return value;
}

export class AlertinyClient {
  #baseUrl;
  #token;
  #timeoutMs;
  #fetch;

  constructor(baseUrl, token, { timeoutMs = 30000, fetch: fetchImpl = globalThis.fetch } = {}) {
    const url = new URL(baseUrl);
    if (!['http:', 'https:'].includes(url.protocol) || !url.hostname || url.username ||
        url.password || url.search || url.hash) {
      throw new TypeError('Invalid Alertiny base URL');
    }
    if (typeof token !== 'string' || !token || /[\r\n]/.test(token)) {
      throw new TypeError('Invalid Bearer token');
    }
    if (!Number.isFinite(timeoutMs) || timeoutMs <= 0 || typeof fetchImpl !== 'function') {
      throw new TypeError('Invalid timeout or fetch implementation');
    }
    this.#baseUrl = url.href.replace(/\/$/, '');
    this.#token = token;
    this.#timeoutMs = timeoutMs;
    this.#fetch = fetchImpl;
  }

  async #request(method, path, payload, authenticated = true) {
    const headers = { Accept: 'application/json' };
    if (authenticated) headers.Authorization = `Bearer ${this.#token}`;
    if (payload !== undefined) headers['Content-Type'] = 'application/json';
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.#timeoutMs);
    try {
      const response = await this.#fetch(`${this.#baseUrl}${path}`, {
        method, headers, body: payload === undefined ? undefined : JSON.stringify(payload),
        redirect: 'manual', signal: controller.signal,
      });
      let data;
      try {
        data = JSON.parse(await response.text());
      } catch {
        if (response.ok) throw new AlertinyNetworkError();
        data = null;
      }
      if (!response.ok) {
        const detail = data && typeof data === 'object' && 'detail' in data ? data.detail : data;
        throw new AlertinyHTTPError(response.status, redact(detail, this.#token));
      }
      return data;
    } catch (error) {
      if (error instanceof AlertinyError) throw error;
      throw new AlertinyNetworkError();
    } finally {
      clearTimeout(timer);
    }
  }

  createMail(payload) { return this.#request('POST', '/api/v1/mails/', payload); }
  sendMail(payload) { return this.#request('POST', '/api/v1/mails/send', payload); }
  listMails() { return this.#request('GET', '/api/v1/mails/'); }
  getMail(id) { return this.#request('GET', `/api/v1/mails/${encodeURIComponent(id)}`); }
  retryMail(id) { return this.#request('POST', `/api/v1/mails/${encodeURIComponent(id)}/retry`); }
  processMail(id) { return this.#request('PUT', `/api/v1/mails/send/${encodeURIComponent(id)}`); }
  getConfig() { return this.#request('GET', '/api/v1/config'); }
  listTemplates() { return this.#request('GET', '/api/v1/config/templates'); }
  getTemplate(name) { return this.#request('GET', `/api/v1/config/templates/${encodeURIComponent(name)}`); }
  getHealth() { return this.#request('GET', '/health', undefined, false); }
}