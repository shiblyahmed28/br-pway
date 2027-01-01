import { DateField } from '@/components/ui/DateField';
import { Input } from 'antd';
import { useTranslation } from 'react-i18next';
import { todayInDhaka } from '@/features/br-common/date';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from './i18n';

const DAY = 24 * 60 * 60 * 1000;

/** Does a paper of this day (`YYYY-MM-DD`) need a reason, when `lateDays` days late is still fine? */
export const isLate = (day: string, lateDays: number, today = todayInDhaka()): boolean =>
  Boolean(day) && (Date.parse(today) - Date.parse(day)) / DAY > lateDays;

interface Props {
  label: string;
  /** Empty: today. */
  value: string;
  reason: string;
  lateDays: number;
  onChange: (patch: { day?: string; reason?: string }) => void;
}

/** The day it happened, never one to come, and the reason when it is entered late. */
export function RealDate({ label, value, reason, lateDays, onChange }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const today = todayInDhaka();
  return (
    <>
      <label className="br-out-field">
        <span>{label}</span>
        <DateField
          aria-label={label}
          max={today}
          value={value || today}
          onChange={(day) => onChange({ day })}
        />
      </label>
      {isLate(value, lateDays, today) && (
        <label className="br-out-field grow">
          <span>
            {t('late.reason')} <b className="br-out-req">*</b>
          </span>
          <Input
            aria-label={t('late.reason')}
            maxLength={300}
            value={reason}
            onChange={(e) => onChange({ reason: e.target.value })}
          />
          <small className="br-out-hint">
            {t('late.hint', { days: localizeDigits(lateDays, i18n.language) })}
          </small>
        </label>
      )}
    </>
  );
}
