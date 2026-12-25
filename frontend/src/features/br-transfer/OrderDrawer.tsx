import { App as AntApp, Button, Checkbox, Drawer, Input, Select } from 'antd';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { errorText } from '@/api/errors';
import {
  usePeople,
  usePlaceOrder,
  type RequestLine,
  type Source,
  type TransferRequest,
} from '@/api/brTransfer';
import { localizeDigits } from '@/i18n/digits';
import { BR_TRANSFER_NS } from './i18n';
import type { Search } from './FinderCard';

interface Props {
  source: Source | null;
  search: Search | null;
  /** The wording of master settings; empty for the built-in one. */
  template?: string;
  requests: TransferRequest[];
  onClose: () => void;
}

/** The order drawer: which request line, how much, the order wording (prefilled, editable), carrier, inspection. */
export function OrderDrawer({ source, search, template = '', requests, onClose }: Props) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const place = usePlaceOrder();
  const people = usePeople(source?.office);
  const bn = i18n.language === 'bn';
  const options = useMemo(
    () =>
      requests.flatMap((r) =>
        r.lines
          .filter((l) => l.item === search?.item && l.qty_ordered < l.qty_needed)
          .map((l) => ({ request: r, line: l })),
      ),
    [requests, search?.item],
  );
  const [lineId, setLineId] = useState('');
  const [qtyEdit, setQtyEdit] = useState<string | null>(null);
  const [textEdit, setTextEdit] = useState<string | null>(null);
  const [carrier, setCarrier] = useState<string | undefined>();
  const [inspect, setInspect] = useState(false);
  const chosen: { request: TransferRequest; line: RequestLine } | undefined =
    options.find((o) => o.line.id === lineId) ??
    options.find((o) => o.request.office.key === search?.office) ??
    options[0];
  const left =
    chosen && source ? Math.min(chosen.line.qty_needed - chosen.line.qty_ordered, source.spare) : 0;
  const qty = qtyEdit ?? String(left);
  // The wording is printed on the challan, so it is always Bangla.
  const values = chosen &&
    source && {
      dest: chosen.request.office.name_bn,
      destination: chosen.request.office.name_bn,
      source: source.office_name_bn,
      item: chosen.line.item_name_bn,
      qty,
      uom: chosen.line.uom,
    };
  const wording = !values
    ? ''
    : template // the wording of master settings
      ? template.replace(/\{(\w+)\}/g, (all, k: string) => values[k as keyof typeof values] ?? all)
      : t('order.wording', { lng: 'bn', ...values });
  const text = textEdit ?? localizeDigits(wording, 'bn');
  const submit = async () => {
    if (!source || !chosen) return;
    try {
      await place.mutateAsync({
        request_line: chosen.line.id,
        source: source.office,
        qty,
        pool: chosen.line.pool || source.pool,
        order_text: text,
        carrier: carrier ?? null,
        inspection: inspect,
      });
      void message.success(t('order.placed'));
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <Drawer open={source !== null} onClose={onClose} title={t('order.title')} width={460}>
      {source && (
        <div className="br-out-grid">
          <div>
            {t('order.from')}: <b>{bn ? source.office_name_bn : source.office_name_en}</b>
          </div>
          <label className="br-out-field">
            <span>{t('order.line')}</span>
            <Select
              aria-label={t('order.line')}
              value={chosen?.line.id}
              placeholder={t('order.pickLine')}
              onChange={(v) => {
                setLineId(v);
                setQtyEdit(null);
                setTextEdit(null);
              }}
              options={options.map((o) => ({
                value: o.line.id,
                label: `${o.request.no} · ${bn ? o.request.office.name_bn : o.request.office.name_en} · ${o.line.item_code}`,
              }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('order.qty')}</span>
            <Input
              aria-label={t('order.qty')}
              value={qty}
              onChange={(e) => setQtyEdit(e.target.value)}
            />
          </label>
          <label className="br-out-field">
            <span>{t('order.text')}</span>
            <Input.TextArea
              aria-label={t('order.text')}
              rows={4}
              value={text}
              onChange={(e) => setTextEdit(e.target.value)}
            />
          </label>
          <label className="br-out-field">
            <span>{t('order.carrier')}</span>
            <Select
              aria-label={t('order.carrier')}
              allowClear
              value={carrier}
              onChange={setCarrier}
              options={people.data?.results.map((p) => ({
                value: p.id,
                label: bn ? p.name_bn : p.name_en,
              }))}
            />
          </label>
          <Checkbox checked={inspect} onChange={(e) => setInspect(e.target.checked)}>
            {t('order.inspect')}
          </Checkbox>
          <Button type="primary" disabled={!chosen} loading={place.isPending} onClick={submit}>
            {t('order.place')}
          </Button>
        </div>
      )}
    </Drawer>
  );
}
