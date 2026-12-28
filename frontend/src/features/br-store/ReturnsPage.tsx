import { App as AntApp, Button, Input, Select, Tabs } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { useStores } from '@/api/brDirectOut';
import { useReq, useReqList, useReturnUnused } from '@/api/brRequisitions';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { StorePicker } from './StorePicker';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import { ReturnRequests } from '@/features/br-mobile/ReturnRequests';
import { DamageTab } from './returns/DamageTab';
import { IssueTab } from './returns/IssueTab';
import { MoveTab } from './returns/MoveTab';
import { OpenRecoveries } from './returns/OpenRecoveries';
import { RecoveredTab } from './returns/RecoveredTab';
import { ReversalTab } from './returns/ReversalTab';
import './br-store.css';

registerBrStoreStrings();

const GRADES = ['NEW', 'SH', 'US'];

/** Returns, tab 1 (docs/mockup/theme.html#returns): unused items come back against the requisition they left on. */
export default function ReturnsPage() {
  const { t } = useTranslation(BR_STORE_NS);
  const stores = useStores();
  const [params, setParams] = useSearchParams();
  const wanted = params.get('tab') ?? 'unused';
  // a row of current stock opens the move tab for its own store
  const office =
    stores.data?.find((s) => s.key === params.get('office'))?.key ?? stores.data?.[0]?.key;
  return (
    <div className="br-page br-out">
      <h1>{t('ret.title')}</h1>
      <p>{t('ret.subtitle')}</p>
      <ReturnRequests />
      {['recovered', 'damage', 'move', 'reversal'].includes(wanted) && (
        <StorePicker
          value={office}
          onChange={(key) =>
            setParams(
              (now) => {
                now.set('office', key);
                return now;
              },
              { replace: true },
            )
          }
        />
      )}
      <Tabs
        activeKey={office || wanted === 'issue' ? wanted : 'unused'}
        onChange={(tab) =>
          setParams(
            (now) => {
              now.set('tab', tab);
              return now;
            },
            { replace: true },
          )
        }
        items={[
          { key: 'unused', label: t('ret.tabs.unused'), children: <UnusedTab /> },
          { key: 'issue', label: t('ret.tabs.issue'), children: <IssueTab /> },
          ...(office
            ? [
                {
                  key: 'recovered',
                  label: t('ret.tabs.recovered'),
                  children: (
                    <>
                      <RecoveredTab key={office} office={office} />
                      <OpenRecoveries office={office} />
                    </>
                  ),
                },
                {
                  key: 'damage',
                  label: t('ret.tabs.damage'),
                  children: <DamageTab key={office} office={office} />,
                },
                {
                  key: 'move',
                  label: t('ret.tabs.move'),
                  children: <MoveTab key={office} office={office} />,
                },
                {
                  key: 'reversal',
                  label: t('ret.tabs.reversal'),
                  children: <ReversalTab key={office} office={office} />,
                },
              ]
            : []),
        ]}
      />
    </div>
  );
}

function UnusedTab() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const list = useReqList('issued');
  const [id, setId] = useState<string | undefined>();
  const [line, setLine] = useState<number | undefined>();
  const [qty, setQty] = useState('');
  const [grade, setGrade] = useState('NEW');
  const [reason, setReason] = useState('');
  const doc = useReq(id);
  const send = useReturnUnused();
  const bn = i18n.language === 'bn';
  const lines = doc.data?.lines.filter((l) => l.issued - l.returned > 0) ?? [];
  const chosen = lines.find((l) => l.line_no === line);
  const submit = async () => {
    if (!id || !line) return;
    try {
      await send.mutateAsync({ id, line_no: line, qty, grade, reason });
      setQty('');
      setReason('');
      void message.success(t('ret.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div>
      <section className="br-out-card">
        <h2>{t('ret.unused')}</h2>
        {list.data?.results.length === 0 && <p>{t('ret.none')}</p>}
        <div className="br-out-grid">
          <label className="br-out-field">
            <span>{t('ret.req')}</span>
            <Select
              aria-label={t('ret.req')}
              value={id}
              onChange={(v) => {
                setId(v);
                setLine(undefined);
              }}
              options={list.data?.results.map((r) => ({
                value: r.id,
                label: `${r.number} · ${bn ? r.requester_bn : r.requester_en}`,
              }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.line')}</span>
            <Select
              aria-label={t('ret.line')}
              value={line}
              disabled={!id}
              onChange={setLine}
              options={lines.map((l) => ({
                value: l.line_no,
                label: `${l.item_code} · ${bn ? l.item_name_bn : l.item_name_en}`,
              }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.qty')}</span>
            <Input aria-label={t('ret.qty')} value={qty} onChange={(e) => setQty(e.target.value)} />
            {chosen && (
              <span className="br-out-hint">
                {t('ret.max', {
                  n: localizeDigits(chosen.issued - chosen.returned, i18n.language),
                })}
              </span>
            )}
          </label>
          <label className="br-out-field">
            <span>{t('ret.grade')}</span>
            <Select
              aria-label={t('ret.grade')}
              value={grade}
              onChange={setGrade}
              options={GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
            />
          </label>
          <label className="br-out-field grow">
            <span>{t('ret.reason')}</span>
            <Input
              aria-label={t('ret.reason')}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
        </div>
        <div className="br-out-actions">
          <Button
            type="primary"
            disabled={!line || !qty}
            loading={send.isPending}
            onClick={() => void submit()}
          >
            {t('ret.submit')}
          </Button>
        </div>
      </section>
    </div>
  );
}
