import { Input, Select, Switch } from 'antd';
import { useTranslation } from 'react-i18next';
import type { Lookup } from '@/api/brDirectOut';
import { BR_STORE_NS } from '../i18n';
import { RealDate } from '../RealDate';
import { SIDES } from './state';
import type { FormState } from './state';

interface Props {
  form: FormState;
  lookup: Lookup;
  onChange: (patch: Partial<FormState>) => void;
}

/** Step 3: the work. The description is filled from the work type until the keeper types their own. */
export function WorkSection({ form, lookup, onChange }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  const toggle = (side: string) =>
    onChange({
      sides: form.sides.includes(side)
        ? form.sides.filter((s) => s !== side)
        : [...form.sides, side],
    });
  return (
    <div>
      <div className="br-out-grid">
        <label className="br-out-field">
          <span>
            {t('out.work.type')} <b className="br-out-req">*</b>
          </span>
          <Select
            aria-label={t('out.work.type')}
            value={form.workType || undefined}
            placeholder={t('out.choose')}
            onChange={(v) => {
              const row = lookup.work_types.find((w) => w.id === v);
              const old = lookup.work_types.find((w) => w.id === form.workType);
              const known = [old?.name_bn, old?.name_en, ''];
              onChange({
                workType: v,
                // printed on the challan and the B.R.E/1730, which are always in Bangla (rule 10)
                description:
                  known.includes(form.description) && row ? row.name_bn : form.description,
              });
            }}
            options={lookup.work_types.map((w) => ({
              value: w.id,
              label: bn ? w.name_bn : w.name_en,
            }))}
          />
        </label>
        <div className="br-out-field">
          <span>{t('out.work.line')}</span>
          <div className="br-out-seg" role="group" aria-label={t('out.work.line')}>
            {SIDES.map((s) => (
              <button
                key={s}
                type="button"
                aria-pressed={form.sides.includes(s)}
                className={form.sides.includes(s) ? 'on' : ''}
                onClick={() => toggle(s)}
              >
                {t(`out.work.side.${s}`)}
              </button>
            ))}
          </div>
        </div>
        <label className="br-out-field">
          <span>{t('out.work.kmFrom')}</span>
          <Input
            aria-label={t('out.work.kmFrom')}
            value={form.kmFrom}
            onChange={(e) => onChange({ kmFrom: e.target.value })}
          />
        </label>
        <label className="br-out-field">
          <span>{t('out.work.kmTo')}</span>
          <Input
            aria-label={t('out.work.kmTo')}
            value={form.kmTo}
            onChange={(e) => onChange({ kmTo: e.target.value })}
          />
        </label>
        <RealDate
          label={t('out.work.realDate')}
          value={form.realDate}
          reason={form.lateReason}
          lateDays={lookup.late_reason_days}
          onChange={({ day, reason }) =>
            onChange({
              ...(day === undefined ? {} : { realDate: day }),
              ...(reason === undefined ? {} : { lateReason: reason }),
            })
          }
        />
      </div>
      <label className="br-out-field">
        <span>{t('out.work.description')}</span>
        <Input.TextArea
          aria-label={t('out.work.description')}
          rows={3}
          value={form.description}
          onChange={(e) => onChange({ description: e.target.value })}
        />
      </label>
      <div className="br-out-recovery">
        <Switch
          aria-label={t('out.work.recovery')}
          checked={form.recovery}
          onChange={(v) => onChange({ recovery: v })}
        />
        <div className="grow">
          <div>{t('out.work.recovery')}</div>
          <div className="br-out-hint">{t('out.work.recoveryHint')}</div>
        </div>
        {form.recovery && (
          <label className="br-out-field" style={{ width: 160 }}>
            <span>{t('out.work.recoveryQty')}</span>
            <Input
              aria-label={t('out.work.recoveryQty')}
              value={form.recoveryQty}
              onChange={(e) => onChange({ recoveryQty: e.target.value })}
            />
          </label>
        )}
      </div>
    </div>
  );
}
