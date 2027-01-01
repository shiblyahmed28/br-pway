import { unitName } from '@/components/ui/Qty';
import { App as AntApp, Button, Input } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { useCreatePr, useLowItems, useSubmitPr, type LowItem } from '@/api/brPurchase';
import { errorText } from '@/api/errors';
import { QtyField } from '@/components/QtyField';
import { ErrorState, LoadingState } from '@/components/states';
import { formatQty } from '@/i18n/decimal';
import { localizeDigits } from '@/i18n/digits';
import { isFtIn } from '@/i18n/lengths';
import { PoolChip } from '@/features/br-items/PoolChip';
import { BR_PURCHASE_NS } from './i18n';

const keyOf = (x: LowItem) => `${x.item}/${x.pool}`;

/** What the store runs short of, with the quantity the server suggests. The In-Charge changes what they like, says why,
 *  and sends it to the AEN/SAEN or keeps it as a draft. An emptied quantity leaves the item out. */
export function LowItems({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_PURCHASE_NS);
  const { message } = AntApp.useApp();
  const go = useNavigate();
  const low = useLowItems(office);
  const create = useCreatePr();
  const submit = useSubmitPr();
  const [typed, setTyped] = useState<Record<string, { qty?: string; rate?: string }>>({});
  const [why, setWhy] = useState('');
  const lang = i18n.language;
  if (low.isError) return <ErrorState title={errorText(low.error)} />;
  if (!low.data) return <LoadingState />;
  const rows = low.data.results;
  if (rows.length === 0) return <p className="br-out-hint">{t('low.none')}</p>;
  const shown = (x: LowItem, v: number) => formatQty(String(v), lang, x.uom);
  const own = (x: LowItem, v: number | null) =>
    !v ? '' : isFtIn(x.uom) ? String(v) : localizeDigits(v, lang);
  const qty = (x: LowItem) => typed[keyOf(x)]?.qty ?? own(x, x.suggested);
  const rate = (x: LowItem) =>
    typed[keyOf(x)]?.rate ?? (x.last_rate ? localizeDigits(x.last_rate, lang) : '');
  const patch = (x: LowItem, part: { qty?: string; rate?: string }) =>
    setTyped((all) => ({ ...all, [keyOf(x)]: { ...all[keyOf(x)], ...part } }));
  const chosen = rows.filter((x) => qty(x).trim());
  const noRate = chosen.filter((x) => !rate(x).trim()).length;
  const save = async (send: boolean) => {
    if (!why.trim() || chosen.length === 0) return void message.error(t('form.required'));
    try {
      const made = await create.mutateAsync({
        office,
        justification: why.trim(),
        lines: chosen.map((x) => ({
          item: x.item,
          pool: x.pool,
          qty: qty(x).trim(),
          est_rate: rate(x).trim() || undefined,
        })),
      });
      // the draft is kept: were it not sent, its own page says so and can send it again
      void go(`/br/pr/${made.id}`);
      if (send) await submit.mutateAsync({ id: made.id });
      void message.success(t(send ? 'low.sent' : 'form.saved'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const busy = create.isPending || submit.isPending;
  return (
    <>
      <div className="br-scroll">
        <table className="br-table">
          <thead>
            <tr>
              <th>{t('low.item')}</th>
              <th className="num">{t('low.stock')}</th>
              <th className="num">{t('low.level')}</th>
              <th className="num">{t('low.use')}</th>
              <th className="num">{t('low.asked')}</th>
              <th className="num">{t('low.want')}</th>
              <th className="num">{t('low.rate')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((x) => (
              <tr key={keyOf(x)}>
                <td>
                  <b>{lang === 'bn' ? x.item_name_bn : x.item_name_en || x.item_name_bn}</b>{' '}
                  <PoolChip code={x.pool} />
                  <div className="br-out-hint">{`${x.item_code} · ${unitName(x.uom, lang)}`}</div>
                </td>
                <td className="num">{shown(x, x.stock)}</td>
                <td className="num">{shown(x, x.reorder_level)}</td>
                <td className="num">{shown(x, x.monthly_use)}</td>
                <td className="num">{shown(x, x.asked)}</td>
                <td className="num br-pr-box">
                  {isFtIn(x.uom) ? (
                    <QtyField
                      aria-label={`${t('low.want')} ${x.item_code}`}
                      uom={x.uom}
                      value={qty(x)}
                      onChange={(v) => patch(x, { qty: v })}
                    />
                  ) : (
                    <Input
                      aria-label={`${t('low.want')} ${x.item_code}`}
                      inputMode="decimal"
                      value={qty(x)}
                      onChange={(e) => patch(x, { qty: e.target.value })}
                    />
                  )}
                </td>
                <td className="num br-pr-box">
                  <Input
                    aria-label={`${t('low.rate')} ${x.item_code}`}
                    inputMode="decimal"
                    placeholder={t('rate.none')}
                    value={rate(x)}
                    onChange={(e) => patch(x, { rate: e.target.value })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="br-out-hint">{t('low.how')}</p>
      {noRate > 0 && <p>{t('rate.toCe', { n: localizeDigits(noRate, lang) })}</p>}
      <div className="br-out-grid">
        <label className="br-out-field grow">
          <span>{t('form.why')}</span>
          <Input
            aria-label={t('low.why')}
            maxLength={500}
            value={why}
            onChange={(e) => setWhy(e.target.value)}
          />
        </label>
      </div>
      <p>
        <Button type="primary" loading={busy} onClick={() => void save(true)}>
          {t('low.send')}
        </Button>{' '}
        <Button disabled={busy} onClick={() => void save(false)}>
          {t('form.save')}
        </Button>
      </p>
    </>
  );
}
