import { App as AntApp, Button, Select, Switch } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useScheduleActions,
  useSchedules,
  type CatalogueReport,
  type Frequency,
  type ReportFilters,
} from '@/api/brReports';
import { useEmployees } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { BR_REPORTS_NS, registerBrReportsStrings } from './i18n';
import './br-reports.css';

registerBrReportsStrings();

const FREQUENCIES: Frequency[] = ['DAILY', 'WEEKLY', 'MONTHLY'];
const FORMATS = ['pdf', 'xlsx', 'docx'] as const;
const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6];

/** "Mail me this report": a person's own scheduled reports, with a form to add one. The mail holds only the offices
 *  the person may see; the server builds it as them on the day. */
export default function ScheduleSection({
  reports,
  filters = {},
}: {
  reports: CatalogueReport[];
  filters?: ReportFilters;
}) {
  const { t, i18n } = useTranslation(BR_REPORTS_NS);
  const { message } = AntApp.useApp();
  const list = useSchedules(true);
  const act = useScheduleActions();
  const bn = i18n.language === 'bn';
  const can = useCan();
  const others = can('br.reports.schedule_others');
  const [who, setWho] = useState('');
  const [search, setSearch] = useState('');
  const people = useEmployees({ q: search, page_size: '20' }, others); // only the picker for "someone else" needs them
  const [code, setCode] = useState('');
  const [frequency, setFrequency] = useState<Frequency>('WEEKLY');
  const [weekday, setWeekday] = useState(0);
  const [day, setDay] = useState(1);
  const [fmt, setFmt] = useState<'pdf' | 'xlsx' | 'docx'>('pdf');
  const run = async (job: Promise<unknown>, ok: string) => {
    try {
      await job;
      void message.success(ok);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  // the store, pool, grade and search chosen above the cards stay with the schedule; a date range never does
  const kept: Record<string, string> = {};
  for (const k of ['office', 'pool', 'grade', 'q'] as const) {
    const v = filters[k];
    if (v) kept[k] = v;
  }
  const when = (f: Frequency, wd: number, dom: number) =>
    f === 'DAILY'
      ? t('schedule.when.DAILY')
      : f === 'WEEKLY'
        ? t('schedule.when.WEEKLY', { day: t(`schedule.weekdays.${wd}`) })
        : t('schedule.when.MONTHLY', { day: localizeDigits(dom, i18n.language) });
  return (
    <section aria-label={t('schedule.title')} className="br-schedule">
      <h2>{t('schedule.title')}</h2>
      <p>{t('schedule.subtitle')}</p>
      {Object.keys(kept).length > 0 && (
        <p className="br-out-hint">
          {t('schedule.keeps', { filters: Object.values(kept).join(', ') })}
        </p>
      )}
      <div className="br-actions" role="group" aria-label={t('schedule.add')}>
        <Select
          aria-label={t('schedule.report')}
          value={code}
          style={{ minWidth: 240 }}
          onChange={setCode}
          options={[
            { value: '', label: t('schedule.report') },
            ...reports.map((r) => ({ value: r.code, label: bn ? r.name_bn : r.name_en })),
          ]}
        />
        <Select
          aria-label={t('schedule.frequency')}
          value={frequency}
          style={{ minWidth: 130 }}
          onChange={setFrequency}
          options={FREQUENCIES.map((f) => ({ value: f, label: t(`schedule.freq.${f}`) }))}
        />
        {frequency === 'WEEKLY' && (
          <Select
            aria-label={t('schedule.weekday')}
            value={weekday}
            style={{ minWidth: 130 }}
            onChange={setWeekday}
            options={WEEKDAYS.map((d) => ({ value: d, label: t(`schedule.weekdays.${d}`) }))}
          />
        )}
        {frequency === 'MONTHLY' && (
          <Select
            aria-label={t('schedule.dayOfMonth')}
            value={day}
            style={{ minWidth: 100 }}
            onChange={setDay}
            options={Array.from({ length: 28 }, (_, i) => ({
              value: i + 1,
              label: localizeDigits(i + 1, i18n.language),
            }))}
          />
        )}
        {reports.find((r) => r.code === code)?.filters.includes('from') && (
          <span className="br-out-hint">{t(`schedule.covers.${frequency}`)}</span>
        )}
        <Select
          aria-label={t('schedule.format')}
          value={fmt}
          style={{ minWidth: 110 }}
          onChange={setFmt}
          options={FORMATS.map((f) => ({
            value: f,
            label: f === 'xlsx' ? 'Excel' : f === 'docx' ? 'Word' : 'PDF',
          }))}
        />
        {others && (
          <Select
            showSearch
            allowClear
            filterOption={false}
            aria-label={t('schedule.forPerson')}
            placeholder={t('schedule.forPerson')}
            value={who || undefined}
            style={{ minWidth: 220 }}
            onSearch={setSearch}
            onChange={(v) => setWho(v ?? '')}
            options={(people.data?.results ?? [])
              .filter((e) => e.user_id)
              .map((e) => ({
                value: e.user_id as string,
                label: `${bn ? e.name_bn : e.name_en} (${bn ? e.designation_name_bn : e.designation_name_en})`,
              }))}
          />
        )}
        <Button
          type="primary"
          disabled={!code}
          loading={act.create.isPending}
          onClick={() =>
            run(
              act.create.mutateAsync({
                report_code: code,
                frequency,
                weekday,
                day_of_month: day,
                fmt,
                ...(Object.keys(kept).length ? { params: kept } : {}),
                ...(others && who ? { owner: who } : {}),
              }),
              t('schedule.added'),
            )
          }
        >
          {t('schedule.add')}
        </Button>
      </div>
      {list.isSuccess && list.data.results.length === 0 && <p>{t('schedule.none')}</p>}
      {list.data?.results.length ? (
        <table className="br-table">
          <thead>
            <tr>
              <th>{t('schedule.report')}</th>
              <th>{t('schedule.frequency')}</th>
              <th>{t('schedule.format')}</th>
              {others && <th>{t('schedule.owner')}</th>}
              <th>{t('schedule.last')}</th>
              <th>{t('schedule.on')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.data.results.map((s) => (
              <tr key={s.id}>
                <td>{bn ? s.report_bn : s.report_en}</td>
                <td>{when(s.frequency, s.weekday, s.day_of_month)}</td>
                <td>{s.fmt.toUpperCase()}</td>
                {others && <td>{s.owner_name}</td>}
                <td>
                  {s.last_sent_on
                    ? `${localizeDigits(s.last_sent_on, i18n.language)} · ${t(`schedule.status.${s.last_status}`, { defaultValue: s.last_status })}`
                    : t('schedule.never')}
                </td>
                <td>
                  <Switch
                    aria-label={`${t('schedule.on')} ${bn ? s.report_bn : s.report_en}`}
                    checked={s.active}
                    onChange={(active) =>
                      run(act.change.mutateAsync({ id: s.id, active }), t('schedule.saved'))
                    }
                  />
                </td>
                <td className="br-actions">
                  <Button
                    aria-label={`${t('schedule.sendNow')} ${bn ? s.report_bn : s.report_en}`}
                    onClick={() => run(act.sendNow.mutateAsync(s.id), t('schedule.sent'))}
                  >
                    {t('schedule.sendNow')}
                  </Button>
                  <Button
                    danger
                    aria-label={`${t('schedule.remove')} ${bn ? s.report_bn : s.report_en}`}
                    onClick={() => run(act.remove.mutateAsync(s.id), t('schedule.removed'))}
                  >
                    {t('schedule.remove')}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </section>
  );
}
