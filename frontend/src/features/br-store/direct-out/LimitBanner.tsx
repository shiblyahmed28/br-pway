import { useTranslation } from 'react-i18next';
import type { LimitCheck } from '@/api/brLimits';
import { BR_STORE_NS } from '../i18n';
import { useLimitWords } from '../LimitText';

/** The warning under the lines when an item goes above the person's limit: it will need approval (the server decides). */
export function LimitBanner({
  over,
}: {
  over: { key: string; name: string; check: LimitCheck }[];
}) {
  const { t } = useTranslation(BR_STORE_NS);
  const words = useLimitWords();
  if (over.length === 0) return null;
  return (
    <div className="br-out-alert warn" role="alert">
      <div>
        <b>{t('limit.title')}</b>{' '}
        {over.map((o) => (
          <span key={o.key} className="br-out-over">
            {o.name}: {words.why(o.check)}; {t('limit.left', { n: words.num(o.check.left ?? 0) })}.
          </span>
        ))}{' '}
        {t('limit.rule')}
      </div>
    </div>
  );
}
