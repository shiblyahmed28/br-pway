import { DatePicker } from 'antd';
import dayjs from 'dayjs';
import type { Dayjs } from 'dayjs';
import 'dayjs/locale/bn-bd';
import preParsePostFormat from 'dayjs/plugin/preParsePostFormat';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import './ui.css';

// Bangla digits in what the calendar writes, and Bangla digits understood in what is typed (locale bn-bd)
dayjs.extend(preParsePostFormat);

const DAY = /^(?:(\d{4})-(\d{2})-(\d{2})|(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}))$/;
const MONTH = /^(?:(\d{4})-(\d{2})|(\d{1,2})[/.-](\d{4}))$/;
const two = (x = '') => x.padStart(2, '0');

/** What was typed, as `YYYY-MM-DD` (or `YYYY-MM`); null while it is not a date. */
export function readDate(typed: string, kind: 'day' | 'month' = 'day'): string | null {
  const text = latinDigits(typed.trim());
  const m = (kind === 'day' ? DAY : MONTH).exec(text);
  if (!m) return null;
  const iso =
    kind === 'day'
      ? m[1]
        ? text
        : `${m[6]}-${two(m[5])}-${two(m[4])}`
      : m[1]
        ? text
        : `${m[4]}-${two(m[3])}`;
  const at = new Date(`${iso}${kind === 'day' ? '' : '-01'}T00:00:00Z`);
  return !Number.isNaN(at.getTime()) && at.toISOString().startsWith(iso) ? iso : null;
}

interface Props {
  id?: string;
  'aria-label'?: string;
  /** `YYYY-MM-DD`, for a month `YYYY-MM`; empty is no date. */
  value?: string | undefined;
  onChange?: (value: string) => void;
  kind?: 'day' | 'month';
  min?: string;
  max?: string;
  disabled?: boolean;
  allowClear?: boolean;
  style?: React.CSSProperties;
}

/** A date in the language of the screen, whatever the language of the browser is: Bangla digits and month names, or
 *  English ones. It can be picked, or typed as dd/mm/yyyy with digits of either kind. */
export function DateField({
  value,
  onChange,
  kind = 'day',
  min,
  max,
  allowClear = false,
  ...rest
}: Props) {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const day = (iso?: string): Dayjs | null =>
    iso ? dayjs(kind === 'day' ? iso : `${iso}-01`) : null;
  const within = (iso: string) => (!min || iso >= min) && (!max || iso <= max);
  const typed = (text: string) => {
    const iso = readDate(text, kind);
    if (iso && iso !== value && within(iso)) onChange?.(iso);
  };
  return (
    // typing counts at once, like in a plain field; the calendar itself waits until the field is left
    <span
      className="ui-date"
      onChange={(e) => e.target instanceof HTMLInputElement && typed(e.target.value)}
    >
      <DatePicker
        {...rest}
        className="ui-date"
        picker={kind === 'day' ? 'date' : 'month'}
        format={kind === 'day' ? ['DD/MM/YYYY', 'YYYY-MM-DD'] : ['MMMM YYYY', 'MM/YYYY', 'YYYY-MM']}
        placeholder={i18n.t(kind === 'day' ? 'ui.datePlaceholder' : 'ui.monthPlaceholder')}
        value={day(value)}
        {...(min ? { minDate: day(min) as Dayjs } : {})}
        {...(max ? { maxDate: day(max) as Dayjs } : {})}
        allowClear={allowClear}
        open={open}
        onOpenChange={setOpen}
        onKeyDown={(e, keepDefault) => {
          // the typed date is already taken, Enter only closes the calendar
          if (e.key !== 'Enter' || !open) return;
          keepDefault();
          setOpen(false);
        }}
        onChange={(at) => onChange?.(at ? readBack(at, kind) : '')}
        cellRender={(current, info) =>
          info.type === 'date' && typeof current === 'object' ? (
            <div className="ant-picker-cell-inner">
              {localizeDigits(current.date(), i18n.language)}
            </div>
          ) : (
            info.originNode
          )
        }
      />
    </span>
  );
}

const readBack = (at: Dayjs, kind: 'day' | 'month') =>
  at.locale('en').format(kind === 'day' ? 'YYYY-MM-DD' : 'YYYY-MM');
