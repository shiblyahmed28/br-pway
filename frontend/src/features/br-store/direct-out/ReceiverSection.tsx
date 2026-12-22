import { Input, Select } from 'antd';
import { useTranslation } from 'react-i18next';
import type { Lookup } from '@/api/brDirectOut';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import type { FormState, ReceiverKind, Via } from './state';

const KINDS: ReceiverKind[] = ['GANG_MEMBER', 'EMPLOYEE', 'OFFICE_USE'];
const VIA: Via[] = ['PHONE', 'IN_PERSON', 'APP'];

interface Props {
  form: FormState;
  lookup: Lookup;
  onChange: (patch: Partial<FormState>) => void;
}

/** Step 1: who receives, and how the request came. */
export function ReceiverSection({ form, lookup, onChange }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  const gang = lookup.gangs.find((g) => g.id === form.gang);
  const people = form.kind === 'GANG_MEMBER' ? (gang?.members ?? []) : lookup.employees;
  const person = people.find((p) => p.id === form.person);
  return (
    <div>
      <div className="br-out-radios" role="radiogroup" aria-label={t('out.receiver.title')}>
        {KINDS.map((k) => (
          <button
            key={k}
            type="button"
            role="radio"
            aria-checked={form.kind === k}
            className={`br-out-radio${form.kind === k ? ' on' : ''}`}
            onClick={() => onChange({ kind: k, gang: '', person: '' })}
          >
            <b>{t(`out.receiver.kind.${k}`)}</b>
            <span>{t(`out.receiver.kindHint.${k}`)}</span>
          </button>
        ))}
      </div>
      {form.kind !== 'OFFICE_USE' && (
        <div className="br-out-grid">
          {form.kind === 'GANG_MEMBER' && (
            <label className="br-out-field">
              <span>{t('out.receiver.gang')}</span>
              <Select
                aria-label={t('out.receiver.gang')}
                value={form.gang || undefined}
                placeholder={t('out.choose')}
                onChange={(v) => onChange({ gang: v, person: '' })}
                options={lookup.gangs.map((g) => ({
                  value: g.id,
                  label: `${t('out.receiver.gangNo', { n: localizeDigits(g.number, i18n.language) })} · ${bn ? g.section_bn : g.section_en}`,
                }))}
              />
            </label>
          )}
          <label className="br-out-field">
            <span>
              {t('out.receiver.person')} <b className="br-out-req">*</b>
            </span>
            <Select
              aria-label={t('out.receiver.person')}
              showSearch
              optionFilterProp="label"
              value={form.person || undefined}
              placeholder={t('out.choose')}
              disabled={form.kind === 'GANG_MEMBER' && !form.gang}
              onChange={(v) => onChange({ person: v })}
              options={people.map((p) => ({
                value: p.id,
                label: `${bn ? p.name_bn : p.name_en} — ${bn ? p.designation_bn : p.designation_en}`,
              }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('out.receiver.mobile')}</span>
            <Input
              readOnly
              value={person?.mobile ? localizeDigits(person.mobile, i18n.language) : ''}
            />
          </label>
        </div>
      )}
      <div className="br-out-field" style={{ maxWidth: 440 }}>
        <span>{t('out.receiver.via')}</span>
        <div className="br-out-seg" role="radiogroup" aria-label={t('out.receiver.via')}>
          {VIA.map((v) => (
            <button
              key={v}
              type="button"
              role="radio"
              aria-checked={form.via === v}
              className={form.via === v ? 'on' : ''}
              onClick={() => onChange({ via: v })}
            >
              {t(`out.receiver.viaKind.${v}`)}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
