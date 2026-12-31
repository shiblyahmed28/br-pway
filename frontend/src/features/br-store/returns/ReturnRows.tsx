import { useTranslation } from 'react-i18next';
import { localizeDigits } from '@/i18n/digits';
import type { ReturnPaper } from '@/api/brUnused';
import { BR_STORE_NS } from '../i18n';
import { ReversalButton } from './ReversalButton';

/** What already came back on one paper; a wrong entry can be reversed from here. */
export function ReturnRows({ rows }: { rows: ReturnPaper[] }) {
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
              <td>{r.grade && t(`out.grade.${r.grade}`)}</td>
              <td>
                {t(`ret.stage.${r.stage}`)}
                {r.note && <div className="br-out-hint">{t('ret.note', { note: r.note })}</div>}
              </td>
              <td>{r.reason}</td>
              <td>
                {r.stage === 'POSTED' && (
                  <ReversalButton
                    kind="return"
                    paper={r.id}
                    number={r.item_code}
                    reversal={r.reversal}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
