import { useTranslation } from 'react-i18next';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';

export interface OverItem {
  name: string;
  limit: string;
  qty: string;
  costUnknown?: boolean;
}

/** The warning under the lines when an item goes over its limit: it will need approval (the server decides). */
export function LimitBanner({ over }: { over: OverItem[] }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  if (over.length === 0) return null;
  return (
    <div className="br-out-alert warn" role="alert">
      <div>
        <b>
          {t(over.every((o) => o.costUnknown) ? 'out.review.needsApproval' : 'out.limit.title')}
        </b>{' '}
        {over.map((o) => (
          <span key={o.name} className="br-out-over">
            {t(o.costUnknown ? 'out.limit.noCost' : 'out.limit.line', {
              item: o.name,
              limit: localizeDigits(o.limit, i18n.language),
              qty: localizeDigits(o.qty, i18n.language),
            })}
          </span>
        ))}{' '}
        {t('out.limit.rule')}
      </div>
    </div>
  );
}
