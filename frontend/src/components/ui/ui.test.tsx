import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import i18n from '@/i18n';
import { setFtInUnits } from '@/i18n/lengths';
import { ThemeProvider } from '@/theme/ThemeProvider';
import { LineChart, PairedBars } from './Chart';
import { DateField, readDate } from './DateField';
import { KeyValue, KpiTile, OtpBox, PaperFrame, QtyStepper, StepTrack } from './parts';
import { Qty, qtyText, unitName } from './Qty';

const show = (ui: React.ReactElement) => render(<ThemeProvider>{ui}</ThemeProvider>);
const speak = (lang: 'bn' | 'en') => act(() => i18n.changeLanguage(lang));
afterEach(() => setFtInUnits([]));

// CO-256
describe('a quantity with its unit', () => {
  it('is in the language of the screen', async () => {
    await speak('bn');
    show(<Qty value="25.000" unit="NOS" />);
    expect(screen.getByText('২৫টি')).toBeInTheDocument();
    await speak('en');
    expect(screen.getByText('25 NOS')).toBeInTheDocument();
  });

  it('knows each unit of the store, feet and inches, and a unit without a name', () => {
    setFtInUnits(['FT']);
    expect(qtyText('3', 'SET', 'bn')).toBe('৩ সেট');
    expect(qtyText('712.5', 'FT', 'bn')).toBe('৭১২′-৬″');
    expect(qtyText(5, 'ROLL', 'bn')).toBe('৫ ROLL');
    expect(unitName('FT', 'bn')).toBe('ফুট');
    expect(qtyText(null, null, 'en')).toBe('0');
  });
});

// CO-221
describe('a date field', () => {
  function Day(props: { kind?: 'day' | 'month'; start: string; max?: string }) {
    const [value, setValue] = useState(props.start);
    return (
      <>
        <DateField
          aria-label="day"
          value={value}
          onChange={setValue}
          {...(props.kind ? { kind: props.kind } : {})}
          {...(props.max ? { max: props.max } : {})}
        />
        <output>{value}</output>
      </>
    );
  }

  it('takes a typed date and closes the calendar with Enter', async () => {
    await speak('bn');
    const user = userEvent.setup();
    show(<Day start="2026-12-16" />);
    const field = screen.getByLabelText('day');
    await user.clear(field);
    await user.type(field, '০৫/১২/২০২৬');
    expect(screen.getByRole('status')).toHaveTextContent('2026-12-05');
    const openCalendar = () =>
      document.querySelector(
        '.ant-picker-dropdown:not(.ant-slide-up-leave, .ant-picker-dropdown-hidden)',
      );
    expect(openCalendar()).not.toBeNull();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(openCalendar()).toBeNull());
    expect(screen.getByRole('status')).toHaveTextContent('2026-12-05');
  });

  it('shows Bangla digits and months on an English browser, also in the calendar', async () => {
    expect(navigator.language).toMatch(/^en/);
    await speak('bn');
    const user = userEvent.setup();
    show(<Day start="2026-12-16" />);
    expect(screen.getByLabelText('day')).toHaveValue('১৬/১২/২০২৬');
    await user.click(screen.getByLabelText('day'));
    const calendar = document.querySelector('.ant-picker-dropdown') as HTMLElement;
    expect(within(calendar).getByText('২০২৬')).toBeInTheDocument();
    expect(within(calendar).getByText(/^ডিসে/)).toBeInTheDocument();
    expect(calendar.textContent).not.toMatch(/[0-9A-Za-z]/);
    await user.click(within(calendar).getByText('২০'));
    expect(screen.getByRole('status')).toHaveTextContent('2026-12-20');
  });

  it('is English on an English screen', async () => {
    await speak('en');
    show(<Day start="2026-12-16" />);
    expect(screen.getByLabelText('day')).toHaveValue('16/12/2026');
  });

  it('takes typed dates with digits of either kind, and none after the last day', async () => {
    await speak('bn');
    show(<Day start="2026-12-16" max="2026-12-31" />);
    const box = screen.getByLabelText('day');
    fireEvent.input(box, { target: { value: '০৫/১২/২০২৬' } });
    expect(screen.getByRole('status')).toHaveTextContent('2026-12-05');
    fireEvent.input(box, { target: { value: '2026-12-07' } });
    expect(screen.getByRole('status')).toHaveTextContent('2026-12-07');
    fireEvent.input(box, { target: { value: '01/01/2027' } });
    expect(screen.getByRole('status')).toHaveTextContent('2026-12-07');
  });

  it('names a month in the language of the screen', async () => {
    await speak('bn');
    show(<Day kind="month" start="2026-11" />);
    expect(screen.getByLabelText('day')).toHaveValue('নভেম্বর ২০২৬');
    await speak('en');
    expect(screen.getByLabelText('day')).toHaveValue('November 2026');
  });

  it('refuses what is no date', () => {
    expect(readDate('31/02/2026')).toBeNull();
    expect(readDate('1/2/26')).toBeNull();
    expect(readDate('1.2.2026')).toBe('2026-02-01');
    expect(readDate('১১/২০২৬', 'month')).toBe('2026-11');
  });
});

describe('the shared parts', () => {
  beforeEach(() => speak('bn'));

  it('steps a quantity with the keyboard and stops at the limits', async () => {
    const user = userEvent.setup();
    function Box() {
      const [n, setN] = useState(90);
      return <QtyStepper label="পরিমাণ" value={n} onChange={setN} step={10} max={100} />;
    }
    show(<Box />);
    const box = screen.getByRole('textbox', { name: 'পরিমাণ' });
    await user.tab(); // less
    await user.tab(); // the box
    await user.tab(); // more
    await user.keyboard('{Enter}');
    expect(box).toHaveValue('১০০');
    expect(screen.getByRole('button', { name: 'বাড়ান' })).toBeDisabled();
    await user.clear(box);
    await user.type(box, '২৫');
    expect(box).toHaveValue('২৫');
  });

  it('takes a code in digits of either kind, pasted too, and Tab leaves the boxes', async () => {
    const user = userEvent.setup();
    function Code() {
      const [code, setCode] = useState('');
      return (
        <>
          <OtpBox label="কোড" value={code} onChange={setCode} />
          <button type="button">{code}</button>
        </>
      );
    }
    show(<Code />);
    await user.tab();
    expect(screen.getByRole('textbox', { name: 'কোড' })).toHaveFocus();
    await user.keyboard('১২৩4');
    expect(screen.getByRole('button')).toHaveTextContent('1234');
    await user.tab();
    expect(screen.getByRole('button')).toHaveFocus(); // the boxes of Ant Design never let go
    await user.tab({ shift: true });
    await user.clear(screen.getByRole('textbox'));
    await user.paste('471 903');
    expect(screen.getByRole('button')).toHaveTextContent('471903');
  });

  it('marks where a paper stands', () => {
    show(
      <StepTrack label="ধাপ" now={1} steps={[{ title: 'ক' }, { title: 'খ' }, { title: 'গ' }]} />,
    );
    const [first, now] = screen.getAllByRole('listitem');
    expect(now).toHaveAttribute('aria-current', 'step');
    expect(first).not.toHaveAttribute('aria-current');
  });

  it('says so when a value is missing', () => {
    show(<KeyValue rows={[['মন্তব্য', '']]} />);
    expect(screen.getByText('তথ্য নেই')).toBeInTheDocument();
  });

  it('a tile is a button only when it opens something, and a paper can be scrolled by keyboard', () => {
    show(
      <>
        <KpiTile name="ক" value="৫" onOpen={() => {}} />
        <KpiTile name="খ" value="৬" />
        <PaperFrame label="কাগজ">{'…'}</PaperFrame>
      </>,
    );
    expect(screen.getAllByRole('button')).toHaveLength(1);
    expect(screen.getByRole('article', { name: 'কাগজ' })).toHaveAttribute('tabindex', '0');
  });

  it.each([
    ['lines', LineChart],
    ['bars', PairedBars],
  ])('a chart (%s) has its figures in a table behind a switch', async (_name, Chart) => {
    const user = userEvent.setup();
    show(
      <Chart
        title="মজুদ"
        months={['নভেম্বর', 'ডিসেম্বর']}
        series={[{ name: 'পশ্চিমাঞ্চল', color: 'red', values: [81, null] }]}
        format={(v) => `${v}%`}
      />,
    );
    expect(screen.getByRole('img', { name: 'মজুদ' }).querySelector('svg')).not.toBeNull();
    await user.click(screen.getByRole('button', { name: 'টেবিল দেখুন' }));
    const table = screen.getByRole('table', { name: 'মজুদ' });
    expect(within(table).getByText('81%')).toBeInTheDocument();
    expect(within(table).getByText('তথ্য নেই')).toBeInTheDocument();
  });
});
