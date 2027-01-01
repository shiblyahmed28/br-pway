import { qtyText } from '@/components/ui/Qty';
import { useTranslation } from 'react-i18next';
import { localizeDigits } from '@/i18n/digits';
import { formatNumber } from '@/features/br-common/format';
import { formatKm } from '@/features/br-org/kmNotation';
import { BR_MOBILE_NS } from './i18n';
import type { MobileReq } from '@/api/brMobile';

/** Names, numbers and kilometres in the language of the screen. */
export function useWords() {
  const { t, i18n } = useTranslation(BR_MOBILE_NS);
  const lang = i18n.language;
  const bn = lang === 'bn';
  const pick = (b: string | undefined, e: string | undefined) => (bn ? b || e : e || b) ?? '';
  return {
    t,
    lang,
    bn,
    pick,
    digits: (v: string | number) => localizeDigits(v, lang),
    qty: (v: string | number | null | undefined) =>
      formatNumber(Number(v ?? 0), lang, Number.isInteger(Number(v ?? 0)) ? 0 : 3),
    qtyUnit: (v: string | number | null | undefined, unit: string) => qtyText(v, unit, lang),
    km: (from: string | number | null | undefined, to: string | number | null | undefined) =>
      [from, to]
        .map((v) => localizeDigits(formatKm(v), lang))
        .filter(Boolean)
        .join(' – '),
  };
}

export type ChipTone = 'blue' | 'gold' | 'blue' | 'red' | 'grey';

/** How a request stands, for the coloured word on the lists. */
export function statusOf(r: Pick<MobileReq, 'state' | 'handing'>): { key: string; tone: ChipTone } {
  if (r.handing === 'READY') return { key: 'ready', tone: 'blue' };
  if (r.state === 'PENDING_APPROVAL') return { key: 'waiting', tone: 'gold' };
  if (r.state === 'REJECTED' || r.state === 'CANCELLED' || r.state === 'EXPIRED')
    return { key: r.state.toLowerCase(), tone: 'red' };
  if (r.state === 'DRAFT') return { key: 'draft', tone: 'gold' };
  if (r.state === 'COMPLETED' && r.handing === 'COLLECTED')
    return { key: 'collected', tone: 'grey' };
  return { key: 'approved', tone: 'blue' };
}

/** Where a message leads inside the phone app; pages that only exist on the desktop open there. */
export function phoneLink(link: string): string {
  if (!link.startsWith('/') || link.startsWith('//')) return '';
  const [path = '', query = ''] = link.split('?');
  const id = new URLSearchParams(query).get('id');
  if (path === '/br/approvals') return id ? `/m/approve/${id}` : '/m/approvals';
  if (path === '/br/requisitions') return id ? `/m/requests/${id}` : '/m/requests';
  return link;
}
