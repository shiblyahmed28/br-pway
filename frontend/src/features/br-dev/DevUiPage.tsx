import { Button, Checkbox, Input, Modal, Radio, Select, Switch, Table, Tabs } from 'antd';
import { openRow } from '@/components/ui/openRow';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useBrConfig } from '@/api/brConfig';
import { PageHead } from '@/components/PageHead';
import { EmptyState, ErrorState, LoadingState } from '@/components/states';
import { LineChart, PairedBars } from '@/components/ui/Chart';
import { DateField } from '@/components/ui/DateField';
import {
  Bar,
  KeyValue,
  KpiRow,
  KpiTile,
  Notice,
  OtpBox,
  PaperFrame,
  QtyStepper,
  Register,
  Sheet,
  StateDot,
  StepTrack,
} from '@/components/ui/parts';
import { Qty, qtyText } from '@/components/ui/Qty';
import { formatDay, formatMonth } from '@/features/br-common/date';
import { Component as NotFoundPage } from '@/routes/NotFoundPage';
import { localizeDigits } from '@/i18n/digits';
import { BR_TOKENS } from '@/theme/br/tokens';
import { BR_DEV_NS, registerBrDevStrings } from './i18n';

registerBrDevStrings();

const DAY = '2026-12-16';
const MONTHS = ['2026-07', '2026-08', '2026-09', '2026-10', '2026-11', '2026-12'];
const TONES = ['good', 'wait', 'bad', 'off'] as const;

/** Every shared part on one page, to hold it beside docs/mockup/theme.html. Only while the server is in debug mode. */
export function Component() {
  const config = useBrConfig();
  if (!config.data) return <LoadingState />;
  return config.data.debug ? <Parts /> : <NotFoundPage />;
}

function Parts() {
  const { t, i18n } = useTranslation(BR_DEV_NS);
  const lang = i18n.language;
  const [qty, setQty] = useState(40);
  const [code, setCode] = useState('');
  const [day, setDay] = useState(DAY);
  const [month, setMonth] = useState('2026-11');
  const [picked, setPicked] = useState(1);
  const [dialog, setDialog] = useState(false);
  const n = (v: number) => localizeDigits(v, lang);
  const rows = [1, 2, 3, 4].map((id) => ({ id, tone: TONES[id - 1] ?? 'good', amount: id * 20 }));
  const months = MONTHS.map((m) => formatMonth(m, lang).split(' ')[0] ?? m);
  const open = rows.find((r) => r.id === picked);
  return (
    <>
      <PageHead
        title={t('title')}
        note={t('note')}
        actions={
          <>
            <Button>{t('actions.plain')}</Button>
            <Button className="br-main-action">{t('actions.main')}</Button>
          </>
        }
      />
      <div className="ui-stack">
        <Sheet>
          <KpiRow>
            {rows.map((r) => (
              <KpiTile
                key={r.id}
                name={t('sample.item', { n: n(r.id) })}
                value={n(r.amount)}
                unit="%"
                state={t(`tone.${r.tone}`)}
                tone={r.tone}
                trend={[4, 6, 5, 7, 6, 8].map((x) => x * r.id)}
                {...(r.id < 3 ? { onOpen: () => setPicked(r.id) } : {})}
              />
            ))}
          </KpiRow>
        </Sheet>
        <Register
          list={
            <Sheet
              title={t('part.register')}
              action={
                <button type="button" className="ui-link">
                  {t('actions.link')}
                </button>
              }
            >
              <Table
                rowKey="id"
                size="middle"
                pagination={false}
                dataSource={rows}
                onRow={(r) => openRow(() => setPicked(r.id), r.id === picked)}
                columns={[
                  { title: t('sample.number'), render: (_, r) => n(200 + r.id) },
                  { title: t('sample.name'), render: (_, r) => t('sample.item', { n: n(r.id) }) },
                  {
                    title: t('sample.amount'),
                    align: 'right',
                    render: (_, r) => <Qty value={r.amount} unit="NOS" />,
                  },
                  {
                    title: t('sample.state'),
                    render: (_, r) => <StateDot tone={r.tone}>{t(`tone.${r.tone}`)}</StateDot>,
                  },
                ]}
              />
            </Sheet>
          }
          paper={
            <PaperFrame
              label={t('sample.paper')}
              signs={[t('sign.receiver', { lng: 'bn' }), t('sign.giver', { lng: 'bn' })]}
            >
              <h2>{t('sample.paper', { lng: 'bn' })}</h2>
              <table>
                <thead>
                  <tr>
                    <th>{t('sample.name', { lng: 'bn' })}</th>
                    <th>{t('sample.amount', { lng: 'bn' })}</th>
                    <th>{t('sample.date', { lng: 'bn' })}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>{t('sample.item', { lng: 'bn', n: localizeDigits(picked, 'bn') })}</td>
                    <td>{qtyText(open?.amount, 'NOS', 'bn')}</td>
                    <td>{formatDay(DAY, 'bn')}</td>
                  </tr>
                </tbody>
              </table>
            </PaperFrame>
          }
        />
        <div className="ui-split">
          <div className="ui-stack">
            <Sheet title={t('part.buttons')} pad>
              <div className="br-dev-row">
                <Button className="br-main-action">{t('actions.main')}</Button>
                <Button type="primary">{t('actions.primary')}</Button>
                <Button onClick={() => setDialog(true)}>{t('sample.dialog')}</Button>
                <Button danger>{t('actions.danger')}</Button>
                <Button size="small">{t('actions.small')}</Button>
              </div>
            </Sheet>
            <Sheet title={t('part.states')} pad>
              <div className="br-dev-row">
                {TONES.map((tone) => (
                  <StateDot key={tone} tone={tone}>
                    {t(`tone.${tone}`)}
                  </StateDot>
                ))}
              </div>
            </Sheet>
            <Sheet title={t('part.notices')} pad>
              <div className="br-dev-stack">
                <Notice tone="wait">{t('notice.wait')}</Notice>
                <Notice tone="bad">{t('notice.bad')}</Notice>
                <Notice tone="good">{t('notice.good')}</Notice>
              </div>
            </Sheet>
            <Sheet title={t('part.qty')} pad>
              <QtyStepper
                label={t('sample.amount')}
                value={qty}
                step={10}
                max={100}
                onChange={setQty}
              />
              <Bar
                label={t('sample.stock')}
                value={qty}
                of={100}
                tone={qty < 30 ? 'wait' : 'good'}
              />
              <span className="ui-sm">
                {t('sample.need', {
                  have: qtyText(qty, 'NOS', lang),
                  need: qtyText(100, 'NOS', lang),
                })}
              </span>
              <Bar label={t('sample.item', { n: n(2) })} value={20} of={100} tone="wait" />
              <Bar label={t('sample.item', { n: n(3) })} value={0} of={100} tone="bad" />
            </Sheet>
            <Sheet title={t('part.otp')} pad>
              <OtpBox label={t('sample.code')} value={code} onChange={setCode} />
              <p className="ui-sm" aria-live="polite">
                {code.length === 6 && t('sample.got', { code: localizeDigits(code, lang) })}
              </p>
            </Sheet>
          </div>
          <div className="ui-stack">
            <Sheet title={t('part.steps')}>
              <StepTrack
                label={t('part.steps')}
                now={2}
                steps={(['draft', 'check', 'send', 'close'] as const).map((s) => ({
                  title: t(`step.${s}`),
                }))}
              />
            </Sheet>
            <Sheet title={t('part.tabs')}>
              <Tabs
                items={[1, 2, 3].map((id) => ({
                  key: String(id),
                  label: t('sample.item', { n: n(id) }),
                  children: (
                    <div className="ui-pad below">
                      <KeyValue
                        rows={[
                          [t('sample.store'), t('sample.item', { n: n(id) })],
                          [t('sample.date'), formatDay(DAY, lang)],
                          [t('sample.remark'), ''],
                        ]}
                      />
                    </div>
                  ),
                }))}
              />
            </Sheet>
            <Sheet title={t('part.fields')} pad>
              <div className="br-dev-fields">
                <Input aria-label={t('sample.name')} placeholder={t('sample.name')} />
                <Select
                  aria-label={t('sample.choose')}
                  placeholder={t('sample.choose')}
                  options={rows.map((r) => ({
                    value: r.id,
                    label: t('sample.item', { n: n(r.id) }),
                  }))}
                />
                <DateField aria-label={t('sample.date')} value={day} onChange={setDay} />
                <DateField
                  aria-label={t('sample.month')}
                  kind="month"
                  value={month}
                  onChange={setMonth}
                />
                <Checkbox>{t('sample.on')}</Checkbox>
                <Switch aria-label={t('sample.on')} defaultChecked />
                <Radio.Group
                  aria-label={t('sample.choose')}
                  defaultValue={1}
                  options={[1, 2].map((v) => ({ value: v, label: t('sample.item', { n: n(v) }) }))}
                />
              </div>
            </Sheet>
            <Sheet title={t('part.page')}>
              <EmptyState title={t('sample.empty')} text={t('sample.emptyText')} />
              <div className="ui-pad">
                <LoadingState />
              </div>
              <div className="ui-pad">
                <ErrorState
                  title={t('sample.error')}
                  text={t('sample.errorText')}
                  onRetry={() => setCode('')}
                />
              </div>
            </Sheet>
          </div>
        </div>
        <div className="ui-split">
          <LineChart
            title={t('part.lines')}
            note={t('chart.note')}
            months={months}
            target={90}
            low={60}
            high={100}
            format={(v) => t('chart.percent', { n: n(v) })}
            series={[
              { name: t('chart.west'), color: BR_TOKENS.rail, values: [81, 84, 83, 86, 88, 91] },
              { name: t('chart.east'), color: BR_TOKENS.yelD, values: [78, 76, 79, 80, 82, 84] },
            ]}
          />
          <PairedBars
            title={t('part.bars')}
            note={t('chart.note')}
            months={months}
            format={n}
            series={[
              {
                name: t('chart.received'),
                color: BR_TOKENS.received,
                values: [12, 9, 15, 11, 8, 14],
              },
              { name: t('chart.issued'), color: BR_TOKENS.issued, values: [9, 10, 12, 12, 9, 11] },
            ]}
          />
        </div>
      </div>
      <Modal
        open={dialog}
        title={t('sample.dialog')}
        onCancel={() => setDialog(false)}
        onOk={() => setDialog(false)}
      >
        {t('notice.wait')}
      </Modal>
    </>
  );
}
