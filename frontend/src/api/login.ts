import { apiFetch } from './client';

/** What the server says after each login step (docs/modules/login.md). */
export interface LoginNext {
  next: 'code' | 'password' | 'done';
  ticket?: string;
  masked_target?: string;
  resend_after?: number;
  sent?: boolean;
  /** "Remember this computer" counts for this person (setting `br.login.web_otp`; never for the Admin). */
  can_remember?: boolean;
}

const post = (path: string, body: unknown = {}) =>
  apiFetch<LoginNext>(`/api/v1/auth/${path}/`, { method: 'POST', body });

export const login = (mobile: string, password: string) => post('login', { mobile, password });
export const askCode = (mobile: string, flow: 'FIRST_LOGIN' | 'RESET') =>
  post('code', { mobile, flow });
export const resendCode = (ticket: string, byEmail = false) =>
  post('code/resend', byEmail ? { ticket, channel: 'email' } : { ticket });
export const confirmCode = (ticket: string, code: string, remember: boolean) =>
  post('code/confirm', { ticket, code, remember });
export const setPassword = (ticket: string, new_password: string) =>
  post('password', { ticket, new_password });
export const logout = () => apiFetch<null>('/api/v1/auth/logout/', { method: 'POST' });
