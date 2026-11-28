export class AlertinyError extends Error {}

export class AlertinyHTTPError extends AlertinyError {
  constructor(status: number, detail: unknown);
  status: number;
  detail: unknown;
}

export class AlertinyNetworkError extends AlertinyError {
  constructor();
}

export class Recipient {
  constructor(email: string);
  email: string;
}

export class JinjaValue {
  constructor(key: string, value: string);
  key: string;
  value: string;
}

export interface MailRequestOptions {
  sender: string;
  template: string;
  jinja_values: JinjaValue[];
  recipient: Recipient[];
  subject?: string | null;
  attachments?: string[];
}

export class MailRequest implements MailRequestOptions {
  constructor(options: MailRequestOptions);
  sender: string;
  template: string;
  jinja_values: JinjaValue[];
  recipient: Recipient[];
  subject: string | null;
  attachments: string[];
}

export interface AlertinyClientOptions {
  timeoutMs?: number;
  fetch?: (url: string, options: any) => Promise<{ ok: boolean; status: number; text(): Promise<string> }>;
}

export class AlertinyClient {
  constructor(baseUrl: string, token: string, options?: AlertinyClientOptions);
  createMail(payload: MailRequestOptions | Record<string, unknown>): Promise<any>;
  sendMail(payload: MailRequestOptions | Record<string, unknown>): Promise<any>;
  listMails(): Promise<any>;
  getMail(id: string): Promise<any>;
  retryMail(id: string): Promise<any>;
  processMail(id: string): Promise<any>;
  getConfig(): Promise<any>;
  listTemplates(): Promise<any>;
  getTemplate(name: string): Promise<any>;
  getHealth(): Promise<any>;
}