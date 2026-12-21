import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';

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
