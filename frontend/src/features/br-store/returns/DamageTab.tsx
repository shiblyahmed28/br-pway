import { App as AntApp, Button, Input } from 'antd';
import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useAddPhotos,
  useCancelDamage,
  useDamageList,
  useSendDamage,
  type MoveRow,
} from '@/api/brMove';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { PaperLines, isFilled, paperLine } from './PaperLines';
import { ReversalButton } from './ReversalButton';
import { RowLines } from './RowLines';

/** Damage tab: report items as damaged or lost (blocked at once), with photos, and follow the reports. */
export function DamageTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const list = useDamageList();
  const send = useSendDamage();
  const addPhotos = useAddPhotos();
  const cancel = useCancelDamage();
  const picker = useRef<HTMLInputElement>(null);
  const [fixing, setFixing] = useState<string>(); // the report that was sent back and is in the form now
  const [lines, setLines] = useState(() => [paperLine()]);
  const [reason, setReason] = useState('');
  const [photos, setPhotos] = useState<File[]>([]);
  const reset = () => {
    setFixing(undefined);
    setLines([paperLine()]);
    setReason('');
    setPhotos([]);
  };
  const submit = async () => {
    const body = {
      office,
      lines: lines.map((l) => ({ item: l.item ?? '', pool: l.pool, grade: l.grade, qty: l.qty })),
      reason,
    };
    try {
      const made = await send.mutateAsync({ id: fixing, body });
      reset(); // the report stands, whatever happens to the photos
      if (photos.length > 0) {
        try {
          await addPhotos.mutateAsync({ id: made.id, files: photos });
        } catch (error) {
          void message.error(t('ret.dmg.photosFailed', { why: errorText(error) }));
          return;
        }
      }
      void message.success(t('ret.dmg.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const correct = (r: MoveRow) => {
    setFixing(r.id);
    setLines(
      r.lines.map((l) =>
        paperLine({
          item: l.item,
          code: l.item_code,
          pool: l.pool,
          grade: l.grade,
          qty: String(Number(l.qty)),
        }),
      ),
    );
    setReason(r.reason);
  };
  const drop = async (id: string) => {
    try {
      await cancel.mutateAsync(id);
      if (fixing === id) reset();
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div>
      <section className="br-out-card">
        <h2>{t('ret.dmg.title')}</h2>
        <p className="br-out-hint">{t('ret.dmg.hint')}</p>
        <PaperLines office={office} lines={lines} onChange={setLines} />
        <div className="br-out-grid">
          <label className="br-out-field grow">
            <span>{t('ret.dmg.reason')}</span>
            <Input
              aria-label={t('ret.dmg.reason')}
              maxLength={300}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          <div className="br-out-field">
            <span>{t('ret.dmg.photos')}</span>
            <input
              ref={picker}
              type="file"
              hidden
              multiple
              accept="image/*,application/pdf"
              aria-label={t('ret.dmg.photos')}
              onChange={(e) => {
                const picked = [...(e.target.files ?? [])]; // before the box is emptied
                setPhotos((now) => [...now, ...picked]);
                e.target.value = '';
              }}
            />
            <Button onClick={() => picker.current?.click()}>
              {photos.length > 0
                ? t('ret.dmg.photoCount', { n: localizeDigits(photos.length, i18n.language) })
                : t('ret.dmg.addPhotos')}
            </Button>
          </div>
        </div>
        <div className="br-out-actions">
          <Button
            type="primary"
            disabled={!lines.every(isFilled) || !reason.trim()}
            loading={send.isPending || addPhotos.isPending}
            onClick={() => void submit()}
          >
            {t(fixing ? 'ret.again' : 'ret.dmg.submit')}
          </Button>
          {fixing && <Button onClick={reset}>{t('ret.notNow')}</Button>}
        </div>
      </section>
      <section className="br-out-card">
        <h2>{t('ret.dmg.list')}</h2>
        <table className="br-out-table">
          <tbody>
            {list.data?.results.map((r) => (
              <tr key={r.id}>
                <td>
                  <RowLines lines={r.lines} />
                  <div className="br-out-hint">{r.reason}</div>
                </td>
                <td>
                  {r.photos > 0 &&
                    t('ret.dmg.photoCount', { n: localizeDigits(r.photos, i18n.language) })}
                </td>
                <td>
                  {t(`ret.dmg.stage.${r.stage}`)}
                  {r.note && <div className="br-out-hint">{t('ret.note', { note: r.note })}</div>}
                </td>
                <td>
                  {r.stage === 'SENT_BACK' && r.mine && (
                    <Button size="small" onClick={() => correct(r)}>
                      {t('ret.correct')}
                    </Button>
                  )}
                  {['WAITING', 'SENT_BACK'].includes(r.stage) && r.mine && (
                    <Button size="small" onClick={() => void drop(r.id)}>
                      {t('ret.dmg.cancel')}
                    </Button>
                  )}
                  {['WRITTEN_OFF', 'REVERSED'].includes(r.stage) && (
                    <ReversalButton
                      kind="damage"
                      paper={r.id}
                      number={r.lines[0]?.item_code ?? ''}
                      reversal={r.reversal}
                    />
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
