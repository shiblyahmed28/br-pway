import { Button, Input, Select } from 'antd';
import { useTranslation } from 'react-i18next';
import { BR_STORE_NS } from '../i18n';
import { ItemSelect } from './ItemSelect';

const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
const GRADES = ['NEW', 'SH', 'US'];

export interface PaperLine {
  key: number;
  item?: string;
  /** Code of an item that was chosen beforehand, so that its name shows. */
  code: string;
  pool: string;
  grade: string;
  qty: string;
  /** Category move only. */
  to_pool: string;
  to_grade: string;
}

let last = 0;
export const paperLine = (part: Partial<PaperLine> = {}): PaperLine => ({
  code: '',
  pool: 'IMP',
  grade: 'NEW',
  qty: '',
  to_pool: 'SAR',
  to_grade: '',
  ...part,
  key: (last += 1),
});
export const isFilled = (l: PaperLine) => Boolean(l.item && l.qty.trim());

interface Props {
  office: string;
  lines: PaperLine[];
  onChange: (lines: PaperLine[]) => void;
  /** Ask where each item goes too. */
  moves?: boolean;
}

/** The items of a damage report or a category move: one row for each, as many as needed. */
export function PaperLines({ office, lines, onChange, moves = false }: Props) {
  const { t } = useTranslation(BR_STORE_NS);
  const words = moves ? 'ret.mv' : 'ret.dmg';
  const patch = (key: number, part: Partial<PaperLine>) =>
    onChange(lines.map((l) => (l.key === key ? { ...l, ...part } : l)));
  const pools = POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) }));
  const grades = GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }));
  const field = (label: string, box: React.ReactNode, wide = false) => (
    <label className={`br-out-field${wide ? ' grow' : ''}`}>
      <span>{label}</span>
      {box}
    </label>
  );
  return (
    <>
      {lines.map((l) => (
        <div key={l.key} className="br-out-grid br-paper-line">
          {field(
            t(`${words}.item`),
            <ItemSelect
              office={office}
              label={t(`${words}.item`)}
              value={l.item}
              onChange={(item) => patch(l.key, { item })}
              code={l.code}
            />,
            true,
          )}
          {field(
            t(moves ? 'ret.mv.from' : 'ret.dmg.pool'),
            <Select
              aria-label={t(moves ? 'ret.mv.from' : 'ret.dmg.pool')}
              value={l.pool}
              onChange={(pool) => patch(l.key, { pool })}
              options={pools}
            />,
          )}
          {field(
            t(`${words}.grade`),
            <Select
              aria-label={t(`${words}.grade`)}
              value={l.grade}
              onChange={(grade) => patch(l.key, { grade })}
              options={grades}
            />,
          )}
          {moves &&
            field(
              t('ret.mv.to'),
              <Select
                aria-label={t('ret.mv.to')}
                value={l.to_pool}
                onChange={(to_pool) => patch(l.key, { to_pool })}
                options={pools}
              />,
            )}
          {moves &&
            field(
              t('ret.mv.toGrade'),
              <Select
                allowClear
                aria-label={t('ret.mv.toGrade')}
                value={l.to_grade || undefined}
                placeholder={t('ret.mv.sameGrade')}
                onChange={(v) => patch(l.key, { to_grade: v ?? '' })}
                options={grades}
              />,
            )}
          {field(
            t(`${words}.qty`),
            <Input
              aria-label={t(`${words}.qty`)}
              value={l.qty}
              onChange={(e) => patch(l.key, { qty: e.target.value })}
            />,
          )}
          {lines.length > 1 && (
            <Button
              aria-label={t('ret.removeLine')}
              onClick={() => onChange(lines.filter((x) => x.key !== l.key))}
            >
              {'✕'}
            </Button>
          )}
        </div>
      ))}
      <Button type="link" onClick={() => onChange([...lines, paperLine()])}>
        {t('ret.addLine')}
      </Button>
    </>
  );
}
