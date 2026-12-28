import { useTranslation } from 'react-i18next';
import { localizeDigits } from '@/i18n/digits';
import type { PaperReversal } from '@/api/brReversal';
import { BR_STORE_NS } from '../i18n';
import { ReversalButton } from './ReversalButton';

export interface ReturnRow {
  id: string;
  item_code: string;
  qty: string | number;
  grade: string;
  reason: string;
  reversal?: PaperReversal | null;
}

/** What already came back on one paper; a wrong entry can be reversed from here. */
export function ReturnRows({ rows }: { rows: ReturnRow[] }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  if (rows.length === 0) return null;
  return (
    <>
      <h3>{t('rev.returns')}</h3>
      <table className="br-out-table">
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.item_code}</td>
              <td className="num">{localizeDigits(Number(r.qty), i18n.language)}</td>
              <td>{t(`out.grade.${r.grade}`)}</td>
              <td>{r.reason}</td>
              <td>
                <ReversalButton
                  kind="return"
                  paper={r.id}
                  number={r.item_code}
                  reversal={r.reversal}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
