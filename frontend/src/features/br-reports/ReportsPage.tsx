import { DateField } from '@/components/ui/DateField';
import { App as AntApp, Button, Drawer, Input, Select } from 'antd';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { useTranslation } from 'react-i18next';
import {
  downloadReport,
  useCatalogue,
  useReportData,
  type CatalogueReport,
  type ReportFilters,
} from '@/api/brReports';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { formatDay } from '@/features/br-common/date';
import { formatNumber } from '@/features/br-common/format';
import { localizeDigits } from '@/i18n/digits';
import { formatFtIn } from '@/i18n/lengths';
import { BR_REPORTS_NS, registerBrReportsStrings } from './i18n';
import ScheduleSection from './ScheduleSection';
import '../br-store/br-store.css';
import './br-reports.css';

registerBrReportsStrings();

/** The report catalogue: grouped cards, one filters bar, a preview drawer and the three downloads. */
export default function ReportsPage() {
  const { t, i18n } = useTranslation(BR_REPORTS_NS);
  const { message } = AntApp.useApp();
  const catalogue = useCatalogue();
  const can = useCan();
  const [params] = useSearchParams(); // a dashboard tile opens its report: ?open=<code>&pool=&q=
  const [filters, setFilters] = useState<ReportFilters>(() => ({
    ...(params.get('pool') ? { pool: params.get('pool') as string } : {}),
    ...(params.get('q') ? { q: params.get('q') as string } : {}),
    ...(params.get('office') ? { office: params.get('office') as string } : {}),
    ...(params.get('from') ? { from: params.get('from') as string } : {}),
    ...(params.get('to') ? { to: params.get('to') as string } : {}),
    ...(params.get('state') ? { state: params.get('state') as string } : {}),
    ...(params.get('stage') ? { stage: params.get('stage') as string } : {}),
  }));
  const [picked, setOpen] = useState<CatalogueReport | null>(null);
  const [dismissed, setDismissed] = useState(false);
  const linked = (catalogue.data?.reports ?? []).find((r) => r.code === params.get('open'));
  const open = picked ?? (dismissed ? null : (linked ?? null));
  const data = useReportData(open?.code ?? null, filters);
  const bn = i18n.language === 'bn';
  const set = (key: keyof ReportFilters) => (value: string) =>
    setFilters((f) => ({ ...f, [key]: value }));
  const reports = catalogue.data?.reports ?? [];
  const download = async (code: string, fmt: 'pdf' | 'xlsx' | 'docx') => {
    try {
      await downloadReport(code, fmt, filters);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const days = (text: string) =>
    text.replace(/\d{4}-\d{2}-\d{2}/g, (d) => formatDay(d, i18n.language));
  const cell = (value: unknown, kind: string, row?: Record<string, unknown>) => {
    if (value === null || value === undefined || value === '') return '';
    if (kind === 'qty' && row?.ft_in === true)
      return localizeDigits(formatFtIn(String(value)), i18n.language); // rails print as feet-inches
    if (kind === 'text' || typeof value === 'boolean') return String(value);
    if (kind === 'date') return days(String(value));
    if (kind === 'money') return formatNumber(Number(value), i18n.language, 2);
    return localizeDigits(Number(value), i18n.language);
  };
  return (
    <div className="br-page br-out">
      <h1>{t('reports.title')}</h1>
      <p>{t('reports.subtitle')}</p>
      <div className="br-actions" role="group" aria-label={t('reports.title')}>
        <Select
          aria-label={t('reports.filters.office')}
          mode="multiple"
          allowClear
          maxTagCount={2}
          optionFilterProp="label"
          placeholder={t('reports.filters.allOffices')}
          value={filters.office ? filters.office.split(',') : []}
          style={{ minWidth: 200 }}
          onChange={(keys: string[]) => set('office')(keys.join(','))}
          options={(catalogue.data?.stores ?? []).map((s) => ({
            value: s.key,
            label: bn ? s.name_bn : s.name_en,
          }))}
        />
        <Select
          aria-label={t('reports.filters.pool')}
          value={filters.pool ?? ''}
          style={{ minWidth: 120 }}
          onChange={set('pool')}
          options={[
            { value: '', label: t('reports.filters.pool') },
            ...(catalogue.data?.pools ?? []).map((p) => ({
              value: p.code,
              label: bn ? p.name_bn : p.name_en,
            })),
          ]}
        />
        <Select
          aria-label={t('reports.filters.grade')}
          value={filters.grade ?? ''}
          style={{ minWidth: 120 }}
          onChange={set('grade')}
          options={[
            { value: '', label: t('reports.filters.grade') },
            ...(catalogue.data?.grades ?? []).map((g) => ({
              value: g.code,
              label: bn ? g.name_bn : g.name_en,
            })),
          ]}
        />
        <Input
          aria-label={t('reports.filters.q')}
          placeholder={t('reports.filters.q')}
          value={filters.q ?? ''}
          style={{ width: 200 }}
          onChange={(e) => set('q')(e.target.value)}
        />
        <DateField
          allowClear
          aria-label={t('reports.filters.from')}
          style={{ width: 160 }}
          value={filters.from}
          onChange={set('from')}
        />
        <DateField
          allowClear
          aria-label={t('reports.filters.to')}
          style={{ width: 160 }}
          value={filters.to}
          onChange={set('to')}
        />
      </div>
      {reports.length === 0 && catalogue.isSuccess && <p>{t('reports.none')}</p>}
      {(catalogue.data?.groups ?? []).map((group) => {
        const inGroup = reports.filter((r) => r.group === group);
        const forms = group === 'forms'; // the monthly return is a page of its own
        if (inGroup.length === 0 && !(forms && can('br.reports.view'))) return null;
        return (
          <section key={group} aria-label={t(`reports.groups.${group}`)}>
            <h2>{t(`reports.groups.${group}`)}</h2>
            <div className="br-cards">
              {forms && can('br.reports.view') && (
                <article className="br-card" aria-label={t('reports.monthly.name')}>
                  <h3>{t('reports.monthly.name')}</h3>
                  <p>{t('reports.monthly.desc')}</p>
                  <div className="br-actions">
                    <Link to="/br/monthly">{t('reports.monthly.open')}</Link>
                  </div>
                </article>
              )}
              {inGroup.map((r) => (
                <article key={r.code} className="br-card" aria-label={bn ? r.name_bn : r.name_en}>
                  <h3>{bn ? r.name_bn : r.name_en}</h3>
                  <p>{bn ? r.desc_bn : r.desc_en}</p>
                  <div className="br-actions">
                    <Button type="primary" onClick={() => setOpen(r)}>
                      {t('reports.open')}
                    </Button>
                    {(['pdf', 'xlsx', 'docx'] as const)
                      .filter((f) => r.formats.includes(f))
                      .map((f) => (
                        <Button
                          key={f}
                          aria-label={`${bn ? r.name_bn : r.name_en} ${f.toUpperCase()}`}
                          onClick={() => download(r.code, f)}
                        >
                          {f === 'xlsx' ? 'Excel' : f === 'docx' ? 'Word' : 'PDF'}
                        </Button>
                      ))}
                  </div>
                </article>
              ))}
            </div>
          </section>
        );
      })}
      {can('br.reports.schedule') && reports.length > 0 && (
        <ScheduleSection reports={reports} filters={filters} />
      )}
      <Drawer
        open={open !== null}
        size={1100}
        title={open ? (bn ? open.name_bn : open.name_en) : ''}
        onClose={() => {
          setOpen(null);
          setDismissed(true);
        }}
        closable={{ 'aria-label': t('reports.close') }}
      >
        {data.isLoading && <p>{t('reports.loading')}</p>}
        {data.isError && <p role="alert">{errorText(data.error)}</p>}
        {data.data && (
          <>
            <p>
              {days(data.data.note_bn)} ·{' '}
              {t('reports.rows', { n: localizeDigits(data.data.count, i18n.language) })}
            </p>
            {data.data.rows.length === 0 ? (
              <p>{t('reports.empty')}</p>
            ) : (
              <div style={{ overflowX: 'auto' }}>
                <table className="br-table">
                  <thead>
                    <tr>
                      {data.data.columns.map((c) => (
                        <th key={c.key} style={{ whiteSpace: 'nowrap' }}>
                          {bn ? c.bn : c.en}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.data.rows.map((row, i) => (
                      <tr key={i} style={row.subtotal ? { fontWeight: 700 } : undefined}>
                        {data.data.columns.map((c) => (
                          <td
                            key={c.key}
                            style={c.key.includes('name') ? undefined : { whiteSpace: 'nowrap' }}
                          >
                            {cell(
                              (!bn && row[`${c.key.replace(/_bn$/, '')}_en`]) || row[c.key],
                              c.kind,
                              row,
                            )}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                  {Object.keys(data.data.totals).length > 0 && (
                    <tfoot>
                      <tr>
                        {data.data.columns.map((c, i) => (
                          <th key={c.key}>
                            {i === 0 && !(c.key in data.data.totals)
                              ? t('reports.total')
                              : c.key in data.data.totals
                                ? cell(data.data.totals[c.key], c.kind)
                                : ''}
                          </th>
                        ))}
                      </tr>
                    </tfoot>
                  )}
                </table>
              </div>
            )}
            {data.data.count > data.data.rows.length && <p>{t('reports.more')}</p>}
          </>
        )}
      </Drawer>
    </div>
  );
}
