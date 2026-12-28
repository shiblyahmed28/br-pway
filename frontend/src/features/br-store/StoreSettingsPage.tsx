import { App as AntApp, Button, Input, InputNumber, Select, Switch, Table, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import {
  useSaveDefaults,
  useSaveOverride,
  useSaveWorkType,
  useStoreSettings,
} from '@/api/brStoreSettings';
import type { Override, StoreSettings, WorkType } from '@/api/brStoreSettings';
import { errorText } from '@/api/errors';
import { useReason } from '@/components/useReason';
import { ErrorState, LoadingState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { ChainsSection } from './ChainsSection';
import { LimitsSection } from './LimitsSection';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import './br-store.css';

registerBrStoreStrings();

const SECTIONS = ['enf', 'lim', 'wf', 'work', 'ret', 'otp', 'num'] as const;
const INSPECTION = 'transfer_receive';
type Answer = 'default' | 'on' | 'off';
const toAnswer = (v: boolean | null): Answer => (v === null ? 'default' : v ? 'on' : 'off');
const fromAnswer = (a: Answer): boolean | null => (a === 'default' ? null : a === 'on');

/** Store settings (docs/mockup/theme.html#settings): enforcement switches with per-store overrides, issue limits,
 *  approval chains, work types; the monthly return, OTP and number series sections point to their own screens. */
export default function StoreSettingsPage() {
  const { t } = useTranslation(BR_STORE_NS);
  const settings = useStoreSettings();
  if (settings.isLoading) return <LoadingState />;
  if (!settings.data)
    return (
      <ErrorState
        title={t('general.errorTitle', { ns: 'settings' })}
        text={errorText(settings.error)}
        onRetry={() => void settings.refetch()}
      />
    );
  const data = settings.data;
  return (
    <div className="br-page">
      <h1>{t('settings.title')}</h1>
      <p>{t('settings.subtitle')}</p>
      <div className="br-set-layout">
        <nav className="br-set-nav" aria-label={t('settings.sections')}>
          {SECTIONS.map((s) => (
            <a key={s} href={`#s-${s}`}>
              {t(`settings.nav.${s}`)}
            </a>
          ))}
        </nav>
        <div className="br-set-body">
          <EnforcementSection data={data} />
          <LimitsSection offices={data.offices} pools={data.pools} />
          <ChainsSection chains={data.chains} subdiv={data.approver_subdiv} />
          <WorkTypesSection rows={data.work_types} />
          <div className="br-set-card" id="s-ret">
            <h2>{t('settings.nav.ret')}</h2>
            <p className="br-set-note">{t('settings.ret.note')}</p>
            <Link to="/admin/settings">{t('settings.ret.link')}</Link>
          </div>
          <div className="br-set-card" id="s-otp">
            <h2>{t('settings.nav.otp')}</h2>
            <p className="br-set-note">{t('settings.otp.note')}</p>
            <Link to="/admin/settings">{t('settings.otp.link')}</Link>
          </div>
          <div className="br-set-card" id="s-num">
            <h2>{t('settings.nav.num')}</h2>
            <p className="br-set-note">{t('settings.num.note')}</p>
            <Link to="/admin/settings/numbering">{t('settings.num.link')}</Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function EnforcementSection({ data }: { data: StoreSettings }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const defaults = data.enforcement.defaults;
  const saveDefaults = useSaveDefaults();
  const saveOverride = useSaveOverride();
  const { ask, prompt } = useReason();
  const [typed, setTyped] = useState(0); // a cancelled amount goes back to the saved one
  const fail = (e: unknown) => void message.error(errorText(e));
  const [office, setOffice] = useState<string | undefined>(undefined);
  const [txn, setTxn] = useState<string>('direct_out');
  const [answer, setAnswer] = useState<Answer>('off');
  const [reason, setReason] = useState('');

  const officeName = (key: string) => {
    const o = data.offices.find((x) => x.key === key);
    return o ? o[`name_${lang}`] : key;
  };
  const txnName = (key: string) =>
    key === INSPECTION
      ? t('settings.enf.inspection')
      : (defaults.incharge[key]?.[`name_${lang}`] ?? key);
  const answerOptions = (['default', 'on', 'off'] as Answer[]).map((a) => ({
    value: a,
    label: t(`settings.enf.answer.${a}`),
  }));

  const addOverride = () => {
    if (!office) return;
    const isInspection = txn === INSPECTION;
    saveOverride.mutate(
      {
        office,
        txn_type: txn,
        incharge_required: isInspection ? null : fromAnswer(answer),
        inspection_required: isInspection ? fromAnswer(answer) : null,
        reason,
      },
      {
        onSuccess: () => {
          setReason('');
          void message.success(t('settings.saved'));
        },
        onError: fail,
      },
    );
  };

  const columns: ColumnsType<Override> = [
    { title: t('settings.enf.office'), dataIndex: 'office', render: (k: string) => officeName(k) },
    { title: t('settings.enf.txn'), dataIndex: 'txn_type', render: (k: string) => txnName(k) },
    {
      title: t('settings.enf.answer.title'),
      key: 'answer',
      render: (_: unknown, r) => {
        const a = toAnswer(r.txn_type === INSPECTION ? r.inspection_required : r.incharge_required);
        return <Tag color={a === 'on' ? 'green' : 'default'}>{t(`settings.enf.answer.${a}`)}</Tag>;
      },
    },
    { title: t('settings.enf.reason'), dataIndex: 'reason' },
    {
      title: '',
      key: 'remove',
      render: (_: unknown, r) => (
        <Button
          size="small"
          aria-label={`${t('settings.remove')} ${r.office} ${r.txn_type}`}
          onClick={() =>
            ask(`${officeName(r.office)}: ${txnName(r.txn_type)}`, (why) =>
              saveOverride.mutate(
                {
                  office: r.office,
                  txn_type: r.txn_type,
                  incharge_required: null,
                  inspection_required: null,
                  reason: why,
                },
                { onError: fail },
              ),
            )
          }
        >
          {t('settings.remove')}
        </Button>
      ),
    },
  ];

  return (
    <div className="br-set-card" id="s-enf">
      <h2>{t('settings.enf.title')}</h2>
      <p className="br-set-note">{t('settings.enf.help')}</p>
      <div className="br-set-sub">{t('settings.enf.defaultTitle')}</div>
      {Object.entries(defaults.incharge).map(([key, row]) => (
        <label className="br-set-toggle" key={key}>
          <Switch
            checked={row.on}
            aria-label={row[`name_${lang}`]}
            loading={saveDefaults.isPending}
            onChange={(on) =>
              ask(row[`name_${lang}`], (why) =>
                saveDefaults.mutate({ incharge: { [key]: on }, reason: why }, { onError: fail }),
              )
            }
          />
          <span>{row[`name_${lang}`]}</span>
        </label>
      ))}
      <div className="br-set-row">
        <label className="br-set-toggle">
          <Switch
            checked={defaults.inspection_transfer}
            aria-label={t('settings.enf.inspection')}
            onChange={(on) =>
              ask(t('settings.enf.inspection'), (why) =>
                saveDefaults.mutate({ inspection_transfer: on, reason: why }, { onError: fail }),
              )
            }
          />
          <span>{t('settings.enf.inspection')}</span>
        </label>
        <span className="br-set-inline">
          {t('settings.enf.minValue')}
          <InputNumber
            key={`${defaults.inspection_min_value}:${typed}`}
            min={0}
            defaultValue={defaults.inspection_min_value}
            aria-label={t('settings.enf.minValue')}
            formatter={(v) => localizeDigits(String(v ?? ''), i18n.language)}
            onBlur={(e) => {
              const digits = e.target.value.replace(/\D/g, '');
              const n = digits === '' ? 0 : Number(digits);
              if (n !== defaults.inspection_min_value)
                ask(
                  t('settings.enf.minValue'),
                  (why) =>
                    saveDefaults.mutate(
                      { inspection_min_value: n, reason: why },
                      { onError: fail },
                    ),
                  () => setTyped((x) => x + 1),
                );
            }}
          />
        </span>
      </div>
      <div className="br-set-note">{t('settings.enf.minValueHelp')}</div>
      <div className="br-set-sub">{t('settings.enf.overrides')}</div>
      <Table
        rowKey={(r) => `${r.office}|${r.txn_type}`}
        size="small"
        columns={columns}
        dataSource={data.enforcement.overrides}
        pagination={false}
        locale={{ emptyText: t('settings.enf.noOverrides') }}
      />
      <div className="br-set-bar">
        <Select
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 240 }}
          value={office}
          placeholder={t('settings.enf.office')}
          aria-label={t('settings.enf.office')}
          onChange={setOffice}
          options={data.offices.map((o) => ({
            value: o.key,
            label: `${o[`name_${lang}`]} (${o.key})`,
          }))}
        />
        <Select
          style={{ minWidth: 220 }}
          value={txn}
          aria-label={t('settings.enf.txn')}
          onChange={setTxn}
          options={[
            ...Object.keys(defaults.incharge).map((k) => ({ value: k, label: txnName(k) })),
            { value: INSPECTION, label: txnName(INSPECTION) },
          ]}
        />
        <Select
          style={{ width: 130 }}
          value={answer}
          aria-label={t('settings.enf.answer.title')}
          onChange={setAnswer}
          options={answerOptions}
        />
        <Input
          style={{ width: 220 }}
          value={reason}
          maxLength={300}
          placeholder={t('settings.enf.reason')}
          aria-label={t('settings.enf.reason')}
          onChange={(e) => setReason(e.target.value)}
        />
        <Button type="primary" disabled={!office || !reason.trim()} onClick={addOverride}>
          {t('settings.enf.addOverride')}
        </Button>
      </div>
      {prompt}
    </div>
  );
}

function WorkTypesSection({ rows }: { rows: WorkType[] }) {
  const { t } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const save = useSaveWorkType();
  const fail = (e: unknown) => void message.error(errorText(e));
  const [code, setCode] = useState('');
  const [nameBn, setNameBn] = useState('');
  const [nameEn, setNameEn] = useState('');
  const columns: ColumnsType<WorkType> = [
    { title: t('settings.work.code'), dataIndex: 'code' },
    { title: t('settings.work.nameBn'), dataIndex: 'name_bn' },
    { title: t('settings.work.nameEn'), dataIndex: 'name_en' },
    {
      title: t('settings.work.active'),
      dataIndex: 'is_active',
      render: (on: boolean, r) => (
        <Switch
          checked={on}
          aria-label={`${t('settings.work.active')} ${r.code}`}
          onChange={(v) => save.mutate({ id: r.id, body: { is_active: v } }, { onError: fail })}
        />
      ),
    },
  ];
  return (
    <div className="br-set-card" id="s-work">
      <h2>{t('settings.work.title')}</h2>
      <p className="br-set-note">{t('settings.work.help')}</p>
      <Table rowKey="id" size="small" columns={columns} dataSource={rows} pagination={false} />
      <div className="br-set-bar">
        <Input
          style={{ width: 160 }}
          value={code}
          placeholder={t('settings.work.code')}
          aria-label={t('settings.work.code')}
          onChange={(e) => setCode(e.target.value)}
        />
        <Input
          style={{ width: 220 }}
          value={nameBn}
          placeholder={t('settings.work.nameBn')}
          aria-label={t('settings.work.nameBn')}
          onChange={(e) => setNameBn(e.target.value)}
        />
        <Input
          style={{ width: 220 }}
          value={nameEn}
          placeholder={t('settings.work.nameEn')}
          aria-label={t('settings.work.nameEn')}
          onChange={(e) => setNameEn(e.target.value)}
        />
        <Button
          type="primary"
          disabled={!code.trim() || !nameBn.trim()}
          onClick={() =>
            save.mutate(
              { body: { code, name_bn: nameBn, name_en: nameEn, sort: rows.length + 1 } },
              {
                onSuccess: () => {
                  setCode('');
                  setNameBn('');
                  setNameEn('');
                },
                onError: fail,
              },
            )
          }
        >
          {t('settings.work.add')}
        </Button>
      </div>
    </div>
  );
}
