import { Button, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import type { StockItem } from '@/api/brDirectOut';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { lineStatus } from './state';
import type { FormState } from './state';

interface Props {
  form: FormState;
  items: Record<string, StockItem>;
  needsIncharge: boolean;
  otpRequired: boolean;
  ready: boolean;
  busy: boolean;
  onSend: () => void;
  onClear: () => void;
}

/** Step 4: the table with an approval chip per line, what will happen, and the one big button. A keeper whose
 *  documents wait for the Store In-Charge sees "Send for approval" instead of the code. */
export function ReviewSection({
  form,
  items,
  needsIncharge,
  otpRequired,
  ready,
  busy,
  onSend,
  onClear,
}: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  const rows = form.lines.filter((l) => l.item);
  const anyOver = rows.some((l) => lineStatus(l, items[l.item]) === 'over');
  const info = needsIncharge
    ? anyOver
      ? 'review.inchargeOver'
      : 'review.incharge'
    : anyOver
      ? 'review.otpOver'
      : otpRequired
        ? 'review.otp'
        : 'review.direct';
  return (
    <div className="br-out-review">
      <table className="br-out-table">
        <thead>
          <tr>
            <th>{t('out.items.item')}</th>
            <th>{t('out.review.category')}</th>
            <th className="num">{t('out.items.qty')}</th>
            <th>{t('out.review.approval')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((l) => {
            const item = items[l.item];
            const over = lineStatus(l, item) === 'over';
            return (
              <tr key={l.key}>
                <td>{item ? (bn ? item.name_bn : item.name_en) : l.item}</td>
                <td>
                  {t(`out.pool.${l.pool}`, { defaultValue: l.pool })} ·{' '}
                  {t(`out.grade.${l.grade}`, { defaultValue: l.grade })}
                </td>
                <td className="num">{localizeDigits(l.qty, i18n.language)}</td>
                <td>
                  <Tag color={over ? 'gold' : 'green'}>
                    {over ? t('out.review.needsApproval') : t('out.review.within')}
                  </Tag>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className="br-out-alert info">{t(`out.${info}`)}</div>
      <div className="br-out-actions">
        <Button onClick={onClear}>{t('out.review.clear')}</Button>
        <Button type="primary" size="large" disabled={!ready} loading={busy} onClick={onSend}>
          {needsIncharge
            ? t('out.review.sendApproval')
            : otpRequired
              ? t('out.review.issueOtp')
              : t('out.review.issue')}
        </Button>
      </div>
      <p className="br-out-hint">{t('out.review.autosaved')}</p>
    </div>
  );
}
