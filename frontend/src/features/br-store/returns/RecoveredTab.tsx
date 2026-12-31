import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useInLookup, useSendReceipt } from '@/api/brStockIn';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { todayInDhaka } from '@/features/br-common/date';
import { BR_STORE_NS } from '../i18n';
import { RealDate } from '../RealDate';
import { ItemSelect } from './ItemSelect';

/** Recovered tab: material back from the work, received against the issue it follows (the 4.4 service). */
export function RecoveredTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lookup = useInLookup(office);
  const send = useSendReceipt();
  const [issue, setIssue] = useState<string>();
  const [item, setItem] = useState<string>();
  const [grade, setGrade] = useState('US');
  const [qty, setQty] = useState('');
  const [day, setDay] = useState(todayInDhaka());
  const [late, setLate] = useState('');
  const submit = async () => {
    if (!issue || !item) return;
    try {
      await send.mutateAsync({
        files: [],
        input: {
          office,
          kind: 'RECOVERED',
          header: {
            received_on: day,
            late_reason: late,
            from_whom: '',
            voucher_no: '',
            issue,
          },
          lines: [{ item, pool: 'SAR', grade, qty, rate: '0' }],
        },
      });
      setQty('');
      void message.success(t('ret.rec.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const bn = i18n.language === 'bn';
  return (
    <section className="br-out-card">
      <h2>{t('ret.rec.title')}</h2>
      <p className="br-out-hint">{t('ret.rec.hint')}</p>
      <div className="br-out-grid">
        <label className="br-out-field grow">
          <span>{t('ret.rec.issue')}</span>
          <Select
            aria-label={t('ret.rec.issue')}
            value={issue}
            onChange={setIssue}
            notFoundContent={t('ret.rec.none')}
            options={lookup.data?.issues.map((i) => ({
              value: i.id,
              label: `${localizeDigits(i.challan_no, i18n.language)} · ${bn ? i.receiver_name_bn : i.receiver_name_en} · ${localizeDigits(Number(i.received), i18n.language)}/${localizeDigits(Number(i.expected ?? i.issued ?? 0), i18n.language)}`,
            }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('ret.rec.item')}</span>
          <ItemSelect office={office} label={t('ret.rec.item')} value={item} onChange={setItem} />
        </label>
        <label className="br-out-field">
          <span>{t('ret.rec.grade')}</span>
          <Select
            aria-label={t('ret.rec.grade')}
            value={grade}
            onChange={setGrade}
            options={['SH', 'US'].map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('ret.rec.qty')}</span>
          <Input
            aria-label={t('ret.rec.qty')}
            value={qty}
            onChange={(e) => setQty(e.target.value)}
          />
        </label>
        <RealDate
          label={t('in.header.receivedOn')}
          value={day}
          reason={late}
          lateDays={lookup.data?.late_reason_days ?? 0}
          onChange={(p) => {
            if (p.day !== undefined) setDay(p.day);
            if (p.reason !== undefined) setLate(p.reason);
          }}
        />
      </div>
      <div className="br-out-actions">
        <Button
          type="primary"
          disabled={!issue || !item || !qty}
          loading={send.isPending}
          onClick={() => void submit()}
        >
          {t('ret.rec.submit')}
        </Button>
      </div>
    </section>
  );
}
