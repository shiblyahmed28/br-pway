import type { MyScope } from '@/api/brScope';

export type PhoneHome = 'requester' | 'store' | 'officer';

const STORE = ['INCHARGE', 'KEEPER'];

/** Which home and which menu a person gets on the phone. */
export function homeOf(scope: MyScope | undefined): PhoneHome {
  const type = scope?.dashboard_type ?? scope?.dashboard_types?.[0] ?? '';
  if (type === 'MOBILE') return 'requester';
  return STORE.includes(type) ? 'store' : 'officer';
}
