import { Qty } from '@/components/ui/Qty';
import { Alert, Button, Drawer, Input, Spin } from 'antd';
import { useTranslation } from 'react-i18next';
import { useWaiting, type InboxRow } from '@/api/brStock';
import { PoolChip } from '@/features/br-items/PoolChip';
import { PaperList } from '@/features/br-common/PaperList';
import { formatQty } from '@/i18n/decimal';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from './i18n';

interface Props {
  id: string;
  comment: string;
  busy: boolean;
  onComment: (text: string) => void;
  onAnswer: (row: InboxRow, action: 'APPROVE' | 'REJECT' | 'RETURN') => void;
  onClose: () => void;
}

/** What an approver reads before answering: the facts and the item lines of one waiting document. */
export function WaitingDrawer({ id, comment, busy, onComment, onAnswer, onClose }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  const doc = useWaiting(id);
  const d = doc.data;
  const qty = (v: number | null | undefined, uom: string) =>
    v === null || v === undefined ? '—' : formatQty(String(v), i18n.language, uom);
  const counted = d?.lines.some((l) => l.counted_qty !== undefined);
  const moved = d?.lines.some((l) => l.to_pool || l.to_grade);
  return (
    <Drawer
      open
      size="large"
      onClose={onClose}
      title={
        d
          ? `${bn ? d.type_name_bn : d.type_name_en} ${localizeDigits(d.number, i18n.language)}`
          : t('approvals.view')
      }
    >
      {doc.isPending && <Spin />}
      {doc.isError && <Alert type="info" showIcon title={t('approvals.gone')} />}
      {d && (
        <>
          <dl className="br-waiting">
            <dt>{t('approvals.col.office')}</dt>
            <dd>{bn ? d.office_name_bn : d.office_name_en}</dd>
            <dt>{t('approvals.fact.asked_by')}</dt>
            <dd>{bn ? d.requester_bn : d.requester_en}</dd>
            {d.facts.map((f, i) => (
              <div key={`${f.key}-${i}`} style={{ display: 'contents' }}>
                <dt>{t(`approvals.fact.${f.key}`)}</dt>
                <dd>{bn ? f.value_bn : f.value_en}</dd>
              </div>
            ))}
          </dl>
          {d.lines.length > 0 && (
            <table className="br-out-table">
              <thead>
                <tr>
                  <th>{t('approvals.line.item')}</th>
                  <th>{t('approvals.line.pool')}</th>
                  {counted && <th className="num">{t('approvals.line.system')}</th>}
                  {counted && <th className="num">{t('approvals.line.counted')}</th>}
                  <th className="num">
                    {t(counted ? 'approvals.line.diff' : 'approvals.line.qty')}
                  </th>
                  {moved && <th>{t('approvals.line.to')}</th>}
                  <th>{t('approvals.line.note')}</th>
                </tr>
              </thead>
              <tbody>
                {d.lines.map((l, i) => (
                  <tr key={`${l.item_code}-${l.pool}-${l.grade}-${i}`}>
                    <td>
                      {l.item_code} · {bn ? l.item_name_bn : l.item_name_en || l.item_name_bn}
                    </td>
                    <td>
                      {l.pool && <PoolChip code={l.pool} />} {l.grade && t(`out.grade.${l.grade}`)}
                    </td>
                    {counted && <td className="num">{qty(l.system_qty, l.uom)}</td>}
                    {counted && <td className="num">{qty(l.counted_qty, l.uom)}</td>}
                    <td className="num">
                      <Qty value={l.qty} unit={l.uom} />
                    </td>
                    {moved && (
                      <td>
                        {l.to_pool && <PoolChip code={l.to_pool} />}{' '}
                        {l.to_grade && t(`out.grade.${l.to_grade}`)}
                      </td>
                    )}
                    <td>{l.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {d.papers.length > 0 && (
            <>
              <h4>{t('approvals.papers')}</h4>
              <PaperList papers={d.papers} />
            </>
          )}
          <Input
            aria-label={t('approvals.comment')}
            placeholder={t('approvals.comment')}
            value={comment}
            maxLength={500}
            onChange={(e) => onComment(e.target.value)}
          />
          <div className="br-out-actions">
            <Button type="primary" disabled={busy} onClick={() => onAnswer(d, 'APPROVE')}>
              {t('approvals.approve')}
            </Button>
            <Button disabled={busy} onClick={() => onAnswer(d, 'RETURN')}>
              {t('approvals.return')}
            </Button>
            <Button danger disabled={busy} onClick={() => onAnswer(d, 'REJECT')}>
              {t('approvals.reject')}
            </Button>
          </div>
        </>
      )}
    </Drawer>
  );
}
