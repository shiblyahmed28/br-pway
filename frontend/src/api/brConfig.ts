import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';

export interface BrConfig {
  demo_mode: boolean;
  default_lang: 'bn' | 'en';
  logo_url: string;
  /** The server runs in debug mode: the page of the shared parts opens. */
  debug?: boolean;
}

export const fetchBrConfig = () => apiFetch<BrConfig>('/api/v1/br/config/');

/** Public BR configuration (demo mode, default language, logo path). */
export function useBrConfig() {
  return useQuery({
    queryKey: ['br-config'],
    queryFn: fetchBrConfig,
    staleTime: 10 * 60_000,
    meta: { silent: true },
  });
}
