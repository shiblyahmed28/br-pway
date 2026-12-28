import { useTranslation } from 'react-i18next';
import type { LimitCheck } from '@/api/brLimits';
import { formatNumber } from '@/features/br-common/format';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import './br-store.css';

registerBrStoreStrings();

/** A quantity as people read it: grouped, with only the decimals it has. */
export const limitNumber = (v: string | number, lang: string): string => {
  const decimals = String(Number(v)).split('.')[1]?.length ?? 0;
  return formatNumber(Number(v), lang, Math.min(decimals, 3));
};

/** The words for one check: the limit, what was drawn this month and what is left; and why it is above. */
export function useLimitWords() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const num = (v: string | number) => limitNumber(v, i18n.language);
  return {
    num,
    /** "Limit 200 per issue, 800 per month · drawn this month 150 · can be issued now 200" */
    stand: (check: LimitCheck): string => {
      const { rule } = check;
      if (!rule) return t('limit.none');
      const parts = [
        rule.per_issue === null ? '' : t('limit.perIssue', { n: num(rule.per_issue) }),
        rule.per_month === null ? '' : t('limit.perMonth', { n: num(rule.per_month) }),
      ].filter(Boolean);
      return [
        `${t(rule.by === 'person' ? 'limit.ofPerson' : 'limit.ofPost')} ${parts.join(', ')}`,
        t('limit.used', { n: num(check.used) }),
        t('limit.left', { n: num(check.left ?? 0) }),
      ].join(' · ');
    },
    why: (check: LimitCheck): string =>
      check.why
        .map((w) =>
          w === 'issue'
            ? t('limit.overIssue', { limit: num(check.rule?.per_issue ?? 0), n: num(check.asked) })
            : t('limit.overMonth', {
                limit: num(check.rule?.per_month ?? 0),
                used: num(check.used),
                n: num(check.asked),
              }),
        )
        .join('; '),
  };
}

/** One line under an item: where the person stands, in the warning colour when it is above the limit. */
export function LimitText({ check }: { check: LimitCheck | null | undefined }) {
  const words = useLimitWords();
  if (!check?.rule) return null;
  return (
    <div className={`br-out-hint${check.over ? ' br-limit-over' : ''}`} data-testid="limit">
      {words.stand(check)}
    </div>
  );
}
