import { useQuery } from '@tanstack/react-query';
import i18n from '@/i18n';
import { apiFetch } from './client';
import { parseErrorResponse } from './errors';

/** Typed client for the BR e-mail, SMS and notification endpoints (docs/API.md, prompt 2.1). */
export interface SmsOutboxRow {
  id: string;
  to: string;
  sender: string;
  text: string;
  encoding: 'GSM7' | 'UCS2';
  parts: number;
  status: 'MOCKED' | 'SENT' | 'FAILED';
  provider: string;
  created_at: string;
}

export interface SmsOutboxPageData {
  count: number;
  results: SmsOutboxRow[];
}

/** The messages the mock SMS adapter took, newest first. Refreshes every 5 seconds while the page is open. */
export function useSmsOutbox(to: string, page: number) {
  return useQuery({
    queryKey: ['br-comms', 'sms-outbox', to, page],
    queryFn: () =>
      apiFetch<SmsOutboxPageData>('/api/v1/br/dev/sms-outbox/', {
        query: { to, page, page_size: 20 },
      }),
    refetchInterval: 5000,
  });
}

// ---------------------------------------------------------------- one-time codes (2.2)
const BASE = '/api/v1/br';

export type OtpPurpose = 'LOGIN' | 'DIRECT_OUT' | 'REQ_COLLECT';

export interface OtpSent {
  challenge_id: string;
  channel: 'email' | 'sms' | 'email+sms';
  masked_target: string;
  resend_after: number;
}

export const sendOtp = (purpose: OtpPurpose) =>
  apiFetch<OtpSent>(`${BASE}/otp/send/`, { method: 'POST', body: { purpose } });

export const verifyOtp = (challenge_id: string, code: string) =>
  apiFetch<{ verified: boolean; purpose: string }>(`${BASE}/otp/verify/`, {
    method: 'POST',
    body: { challenge_id, code },
  });

export interface OtpPreference {
  mode: 'email' | 'sms' | 'both' | 'user_choice';
  can_choose: boolean;
  channel: 'email' | 'sms';
  has_email: boolean;
  has_mobile: boolean;
}

export const useOtpPreference = () =>
  useQuery({
    queryKey: ['br-comms', 'otp-preference'],
    queryFn: () => apiFetch<OtpPreference>(`${BASE}/otp/preference/`),
  });

export const saveOtpPreference = (channel: 'email' | 'sms') =>
  apiFetch<OtpPreference>(`${BASE}/otp/preference/`, { method: 'PATCH', body: { channel } });

export const unlockOtp = (employeeId: string) =>
  apiFetch<{ unlocked: boolean }>(`${BASE}/users/${employeeId}/unlock-otp/`, { method: 'POST' });

/** The set-password pages are public (nobody is signed in). Plain fetch: the shared client adds a token. The marker header is
 *  what the server asks of a request without credentials (D-BR-019). */
async function publicPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${BASE}/auth/set-password/${path}/`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      'X-BR-Public': '1',
      'Accept-Language': i18n.language,
    },
    body: JSON.stringify(body),
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) throw parseErrorResponse(response.status, payload);
  return payload as T;
}

export interface SetPasswordRequested {
  challenge_id: string;
  masked_target: string;
  resend_after: number;
}

export const requestSetPassword = (who: { identity?: string; token?: string }) =>
  publicPost<SetPasswordRequested>('request', who);

export const confirmSetPassword = (v: {
  challenge_id: string;
  code: string;
  new_password: string;
}) => publicPost<{ ok: boolean }>('confirm', v);
