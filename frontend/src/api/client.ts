import i18n from '@/i18n';
import { ApiError, networkError, parseErrorResponse } from './errors';

type TokenProvider = () => string | null;
type OrganizationProvider = () => string | null;

let tokenProvider: TokenProvider = () => null;
// Set by api/organization.ts (the organization switcher); without it the server uses the default membership.
let organizationProvider: OrganizationProvider = () => null;

export function setTokenProvider(provider: TokenProvider): void {
  tokenProvider = provider;
}
export function setOrganizationProvider(provider: OrganizationProvider): void {
  organizationProvider = provider;
}

const API_BASE = import.meta.env.VITE_API_BASE ?? '';

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined>;
  /** Required by docs/API.md for POSTs that post stock, approve, issue, receive or create documents. */
  idempotencyKey?: string;
  ifMatch?: string;
  signal?: AbortSignal;
}

export function buildHeaders(options: RequestOptions): Headers {
  const headers = new Headers({ Accept: 'application/json', 'Accept-Language': i18n.language });
  const token = tokenProvider();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const organization = organizationProvider();
  if (organization) headers.set('X-Organization-Id', organization);
  if (options.idempotencyKey) headers.set('Idempotency-Key', options.idempotencyKey);
  if (options.ifMatch) headers.set('If-Match', options.ifMatch);
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');
  return headers;
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

/** The single HTTP entry point of the app (AGENTS.md: all frontend HTTP calls go through src/api/). */
export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const url = new URL(`${API_BASE}${path}`, window.location.origin);
  for (const [k, v] of Object.entries(options.query ?? {})) {
    if (v !== undefined) url.searchParams.set(k, String(v));
  }
  let response: Response;
  try {
    response = await fetch(url, {
      method: options.method ?? 'GET',
      headers: buildHeaders(options),
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw networkError();
  }
  const payload = await readJson(response);
  if (!response.ok) throw parseErrorResponse(response.status, payload);
  return payload as T;
}

export { ApiError };
