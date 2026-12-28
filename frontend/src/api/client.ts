import { canonicalSearch } from '@/i18n/digits';
import i18n from '@/i18n';
import { ApiError, networkError, parseErrorResponse } from './errors';

type OrganizationProvider = () => string | null;

// Set by the AuthProvider: the API no longer knows our session (it ended, here or elsewhere).
let unauthorizedHandler: () => void = () => undefined;
// Set by api/organization.ts (the organization switcher); without it the server uses the default membership.
let organizationProvider: OrganizationProvider = () => null;

export function setUnauthorizedHandler(handler: () => void): void {
  unauthorizedHandler = handler;
}
export function setOrganizationProvider(provider: OrganizationProvider): void {
  organizationProvider = provider;
}

const API_BASE = import.meta.env.VITE_API_BASE ?? '';

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  query?: Record<string, string | number | boolean | string[] | undefined>;
  /** Required by docs/API.md for POSTs that post stock, approve, issue, receive or create documents. */
  idempotencyKey?: string;
  ifMatch?: string;
  signal?: AbortSignal;
  /** The page asks on its own (a poll), not the person: the server does not count it as use of the session. */
  background?: boolean;
}

/** The value a change must repeat in a header, so that another website cannot send it (docs/modules/login.md). */
const csrfToken = () => /(?:^|;\s*)csrftoken=([^;]+)/.exec(document.cookie)?.[1] ?? '';

export function buildHeaders(options: RequestOptions): Headers {
  const headers = new Headers({ Accept: 'application/json', 'Accept-Language': i18n.language });
  const csrf = csrfToken();
  if (csrf && (options.method ?? 'GET') !== 'GET') headers.set('X-CSRFToken', csrf);
  if (options.background) headers.set('X-Background', '1');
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
    if (Array.isArray(v)) v.forEach((one) => url.searchParams.append(k, one));
    else if (v !== undefined)
      url.searchParams.set(k, k === 'search' ? canonicalSearch(String(v)) : String(v));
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
  return finish<T>(response);
}

async function finish<T>(response: Response): Promise<T> {
  const payload = await readJson(response);
  if (!response.ok) {
    if (response.status === 401) unauthorizedHandler();
    throw parseErrorResponse(response.status, payload);
  }
  return payload as T;
}

/** A binary answer (GET unless told otherwise) (e.g. the organization logo); null when the server answers 204. */
export async function apiBlob(path: string, options: RequestOptions = {}): Promise<Blob | null> {
  let response: Response;
  try {
    response = await fetch(new URL(`${API_BASE}${path}`, window.location.origin), {
      method: options.method ?? 'GET',
      headers: buildHeaders(options),
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw networkError();
  }
  if (!response.ok) return finish<null>(response);
  return response.status === 204 ? null : response.blob();
}

/** A POST that answers with a file, or with JSON when the file will come later (report exports). */
export async function apiFileOrJson<T>(
  path: string,
  body: unknown,
): Promise<{ file: Blob; name: string } | { json: T }> {
  let response: Response;
  try {
    response = await fetch(new URL(`${API_BASE}${path}`, window.location.origin), {
      method: 'POST',
      headers: buildHeaders({ method: 'POST', body }),
      body: JSON.stringify(body),
    });
  } catch {
    throw networkError();
  }
  const disposition = response.headers.get('Content-Disposition');
  if (!response.ok || !disposition) return { json: await finish<T>(response) };
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? 'download';
  return { file: await response.blob(), name };
}

/** A `multipart/form-data` POST (file uploads); the browser sets the content type with its boundary. */
export async function apiUpload<T>(
  path: string,
  form: FormData,
  options: { idempotencyKey?: string } = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(new URL(`${API_BASE}${path}`, window.location.origin), {
      method: 'POST',
      headers: buildHeaders({ method: 'POST', idempotencyKey: options.idempotencyKey }),
      body: form,
    });
  } catch {
    throw networkError();
  }
  return finish<T>(response);
}

export { ApiError };
