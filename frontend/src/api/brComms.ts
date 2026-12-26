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

/** Ends this sign-in's verified code session; the shell calls it just before it signs out (D-BR-048 (3)). */
export const endOtpSession = () =>
  apiFetch<{ ended: number }>(`${BASE}/otp/end-session/`, { method: 'POST' }).catch(
    () => undefined,
  );

export const unlockOtp = (employeeId: string) =>
  apiFetch<{ unlocked: boolean }>(`${BASE}/users/${employeeId}/unlock-otp/`, { method: 'POST' });

/** The set-password pages are public (nobody is signed in). Plain fetch: the shared client adds a token. */
async function publicPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${BASE}/auth/set-password/${path}/`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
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
}) => publicPost<{ ok: boolean; username?: string }>('confirm', v);

// ---------------------------------------------------------------- notifications (2.3, screens 2.4)
export type NotifyChannel = 'IN_APP' | 'EMAIL' | 'SMS' | 'PUSH';

export interface MatrixRow {
  recipient_kind: string;
  channels: Record<NotifyChannel, boolean>;
}
export interface MatrixEvent {
  code: string;
  module: string;
  name_bn: string;
  name_en: string;
  admin_copy: boolean;
  rows: MatrixRow[];
}
export interface MatrixData {
  channels: NotifyChannel[];
  sms_provider: string;
  events: MatrixEvent[];
}
export interface MatrixCellChange {
  event_code: string;
  recipient_kind: string;
  channel: NotifyChannel;
  enabled: boolean;
}

const NOTIFY = `${BASE}/notify`;

export const useNotifyMatrix = () =>
  useQuery({
    queryKey: ['br-comms', 'matrix'],
    queryFn: () => apiFetch<MatrixData>(`${NOTIFY}/matrix/`),
  });

export const saveNotifyMatrix = (cells: MatrixCellChange[]) =>
  apiFetch<MatrixData>(`${NOTIFY}/matrix/`, { method: 'PUT', body: { cells } });

export interface TemplatePost {
  post: string;
  name_en: string;
  name_bn: string;
}

/** The posts a matrix row may be added for (D-BR-062). */
export const useNotifyPosts = () =>
  useQuery({
    queryKey: ['br-comms', 'posts'],
    queryFn: () => apiFetch<TemplatePost[]>(`${NOTIFY}/posts/`),
  });

export interface WordingRow {
  event_code: string;
  channel: 'IN_APP' | 'EMAIL' | 'SMS';
  lang: 'bn' | 'en';
  subject: string;
  body: string;
  source: 'default' | 'custom' | 'missing';
  version: number;
  variables: string[];
}

export const useNotifyTemplates = () =>
  useQuery({
    queryKey: ['br-comms', 'templates'],
    queryFn: () => apiFetch<{ results: WordingRow[] }>(`${NOTIFY}/templates/`),
  });

export const saveNotifyTemplate = (
  v: Pick<WordingRow, 'event_code' | 'channel' | 'lang' | 'subject' | 'body'>,
) => apiFetch<{ version: number }>(`${NOTIFY}/templates/`, { method: 'PUT', body: v });

export const resetNotifyTemplate = (v: Pick<WordingRow, 'event_code' | 'channel' | 'lang'>) =>
  apiFetch<void>(`${NOTIFY}/templates/`, { method: 'DELETE', query: v });

export interface WordingPreview {
  subject: string;
  body: string;
  encoding?: 'GSM7' | 'UCS2';
  length?: number;
  parts?: number;
}

export const previewNotifyTemplate = (v: {
  event_code: string;
  channel: string;
  subject: string;
  body: string;
}) => apiFetch<WordingPreview>(`${NOTIFY}/templates/preview/`, { method: 'POST', body: v });

export type DeliveryStatus = 'PENDING' | 'SENT' | 'FAILED' | 'PENDING_DEVICE' | 'SKIPPED';

export interface DeliveryRow {
  id: string;
  event_code: string;
  event_id: string;
  office_key: string | null;
  recipient_name: string;
  recipient_kind: string;
  address: string;
  channel: NotifyChannel;
  lang: string;
  subject: string;
  body: string;
  status: DeliveryStatus;
  attempts: number;
  next_attempt_at: string | null;
  sent_at: string | null;
  error: string;
  ref_type: string;
  ref_id: string;
  created_at: string;
}

export interface DeliveryFilters {
  event?: string;
  channel?: string;
  status?: string;
  from?: string;
  to?: string;
  q?: string;
}

export const useDeliveries = (filters: DeliveryFilters, page: number) =>
  useQuery({
    queryKey: ['br-comms', 'deliveries', filters, page],
    queryFn: () =>
      apiFetch<{ count: number; results: DeliveryRow[] }>(`${NOTIFY}/deliveries/`, {
        query: { ...filters, page, page_size: 20 },
      }),
  });

export const resendDelivery = (id: string) =>
  apiFetch<DeliveryRow>(`${NOTIFY}/deliveries/${id}/resend/`, { method: 'POST' });

export interface InboxItem {
  id: string;
  event_code: string;
  subject: string;
  body: string;
  link: string;
  office_key: string | null;
  read_at: string | null;
  created_at: string;
}

export interface MineRow {
  id: string;
  event_code: string;
  channel: 'IN_APP' | 'EMAIL' | 'SMS' | 'PUSH';
  status: string;
  subject: string;
  body: string;
  sent_at: string | null;
  created_at: string;
}

/** Everything sent to the signed-in person on every channel (D-BR-061). */
export const useMyMessages = (page: number) =>
  useQuery({
    queryKey: ['br-comms', 'mine', page],
    queryFn: () =>
      apiFetch<{ count: number; results: MineRow[] }>(`${NOTIFY}/mine/`, {
        query: { page, page_size: 20 },
      }),
  });

/** The number on the bell; polled every 30 seconds. */
export const useBellCount = () =>
  useQuery({
    queryKey: ['br-comms', 'bell'],
    queryFn: () => apiFetch<{ unread: number }>(`${NOTIFY}/inbox/unread-count/`),
    refetchInterval: 30_000,
    meta: { silent: true },
  });

/** The messages come back in the language of the screen, so the language is part of the cache key. */
export const useInbox = (enabled: boolean, language: string = i18n.language) =>
  useQuery({
    queryKey: ['br-comms', 'inbox', language],
    queryFn: () =>
      apiFetch<{ count: number; results: InboxItem[] }>(`${NOTIFY}/inbox/`, {
        query: { page_size: 20 },
      }),
    enabled,
  });

export const markInboxRead = (id: string) =>
  apiFetch<InboxItem>(`${NOTIFY}/inbox/${id}/read/`, { method: 'POST' });

export const markInboxAllRead = () =>
  apiFetch<{ marked: number }>(`${NOTIFY}/inbox/read-all/`, { method: 'POST' });
