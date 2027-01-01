import { BarChart, LineChart as Lines } from 'echarts/charts';
import { GridComponent, MarkLineComponent, TooltipComponent } from 'echarts/components';
import { init, use as register } from 'echarts/core';
import type { EChartsCoreOption } from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { BR_FONT_FAMILY, BR_TOKENS as T } from '@/theme/br/tokens';
import { Sheet } from './parts';
import './ui.css';

// Chart rules of docs/KPI.md: one scale, each line named at its end, a table behind a switch, yellow and red only warn.
register([BarChart, Lines, GridComponent, MarkLineComponent, TooltipComponent, SVGRenderer]);

export interface Series {
  name: string;
  color: string;
  /** One value per month; null where there is none. */
  values: (number | null)[];
}
interface Props {
  title: string;
  note?: string;
  /** The names of the months, in the language of the screen. */
  months: string[];
  series: Series[];
  /** How a value is written, unit included. */
  format: (value: number) => string;
}

const text = { fontFamily: BR_FONT_FAMILY, fontSize: 13, color: T.mut };
const axes = (months: string[], format: Props['format'], range: object) => ({
  animation: false,
  textStyle: text,
  xAxis: {
    type: 'category',
    data: months,
    axisTick: { show: false },
    axisLine: { lineStyle: { color: T.field } },
    axisLabel: { ...text, interval: 0, hideOverlap: true },
  },
  yAxis: {
    type: 'value',
    splitNumber: 4,
    splitLine: { lineStyle: { color: T.ln2 } },
    axisLabel: { ...text, formatter: format },
    ...range,
  },
  tooltip: {
    trigger: 'axis',
    backgroundColor: T.ink,
    borderWidth: 0,
    textStyle: { ...text, color: T.white },
    valueFormatter: (v: unknown) => (typeof v === 'number' ? format(v) : '–'),
  },
});

function Draw({ option, label }: { option: EChartsCoreOption; label: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!box.current) return;
    const size = { width: box.current.clientWidth || 680, height: box.current.clientHeight || 250 };
    const chart = init(box.current, null, { renderer: 'svg', ...size });
    chart.setOption(option);
    const fit = () => chart.resize({ width: 'auto', height: 'auto' });
    window.addEventListener('resize', fit);
    return () => {
      window.removeEventListener('resize', fit);
      chart.dispose();
    };
  }, [option]);
  return <div ref={box} className="ui-chart-draw" role="img" aria-label={label} />;
}

function ChartSheet({
  title,
  note,
  months,
  series,
  format,
  option,
  legend,
}: Props & { option: EChartsCoreOption; legend?: boolean }) {
  const { t } = useTranslation();
  const [table, setTable] = useState(false);
  return (
    <Sheet
      title={title}
      {...(note ? { note } : {})}
      action={
        <button type="button" className="ui-link" onClick={() => setTable(!table)}>
          {t(table ? 'ui.showChart' : 'ui.showTable')}
        </button>
      }
    >
      {table ? (
        <table className="ui-table" aria-label={title}>
          <thead>
            <tr>
              <th>{t('ui.period')}</th>
              {series.map((s) => (
                <th key={s.name} className="num">
                  {s.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {months.map((m, i) => (
              <tr key={m}>
                <th scope="row">{m}</th>
                {series.map((s) => {
                  const v = s.values[i];
                  return (
                    <td key={s.name} className="num">
                      {v === null || v === undefined ? t('noData') : format(v)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="ui-chart">
          {legend && (
            <div className="ui-legend">
              {series.map((s) => (
                <span key={s.name}>
                  <i style={{ background: s.color }} />
                  {s.name}
                </span>
              ))}
            </div>
          )}
          <Draw option={option} label={title} />
        </div>
      )}
    </Sheet>
  );
}

/** One line per zone or office, named at its end, with the target as a dashed line. */
export function LineChart({
  target,
  low,
  high,
  ...props
}: Props & { target?: number; low?: number; high?: number }) {
  const { t } = useTranslation();
  const { months, series, format } = props;
  const range = {
    ...(low === undefined ? {} : { min: low }),
    ...(high === undefined ? {} : { max: high }),
  };
  const option = {
    ...axes(months, format, range),
    grid: { left: 52, right: 130, top: 16, bottom: 28 },
    series: series.map((s, i) => ({
      type: 'line',
      name: s.name,
      data: s.values,
      color: s.color,
      symbol: 'circle',
      symbolSize: (_: unknown, p: { dataIndex: number }) =>
        p.dataIndex === months.length - 1 ? 9 : 0,
      lineStyle: { width: 2.5 },
      endLabel: {
        show: true,
        distance: 10,
        color: T.ink,
        fontWeight: 650,
        fontFamily: BR_FONT_FAMILY,
        formatter: (p: { value: unknown }) =>
          `${s.name} ${typeof p.value === 'number' ? format(p.value) : ''}`,
      },
      labelLayout: { moveOverlap: 'shiftY' },
      ...(i === 0 && target !== undefined
        ? {
            markLine: {
              silent: true,
              symbol: 'none',
              data: [{ yAxis: target }],
              lineStyle: { color: T.ink, type: 'dashed', width: 1.5 },
              label: {
                position: 'insideStartTop',
                color: T.ink,
                formatter: `${t('ui.target')} ${format(target)}`,
              },
            },
          }
        : {}),
    })),
  };
  return <ChartSheet {...props} option={option} />;
}

/** Two bars per month, such as received and issued. */
export function PairedBars(props: Props) {
  const option = {
    ...axes(props.months, props.format, {}),
    grid: { left: 52, right: 14, top: 12, bottom: 28 },
    series: props.series.map((s) => ({
      type: 'bar',
      name: s.name,
      data: s.values,
      color: s.color,
      barMaxWidth: 20,
      barGap: '10%',
    })),
  };
  return <ChartSheet {...props} option={option} legend />;
}
