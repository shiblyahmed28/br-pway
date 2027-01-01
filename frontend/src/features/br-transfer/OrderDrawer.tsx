import { Unit } from '@/components/ui/Qty';
import { App as AntApp, Button, Checkbox, Drawer, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { errorText } from '@/api/errors';
import {
  useFinder,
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
type Picked = Record<string, { qty: string; pool: string }>;

const left = (l: RequestLine) => l.qty_needed - l.qty_ordered;

/** The order drawer: one request, and how much of each of its items this store sends. All go on one challan. */
export function OrderDrawer({ source, search, template = '', requests, onClose }: Props) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const place = usePlaceOrder();
  const people = usePeople(source?.office);
  const bn = i18n.language === 'bn';
  // the server said who orders for the store that was asked for: only its requests
  const options = requests.filter((r) => !search?.office || r.office.key === search.office);
  const [requestId, setRequestId] = useState('');
  const [picked, setPicked] = useState<Picked>({});
  const [textEdit, setTextEdit] = useState<string | null>(null);
  const [carrier, setCarrier] = useState<string | undefined>();
  const [inspect, setInspect] = useState(false);
  const request =
    options.find((r) => r.id === requestId) ??
    options.find((r) => r.lines.some((l) => l.item === search?.item && left(l) > 0)) ??
    options[0];
  const open = request?.lines.filter((l) => left(l) > 0) ?? [];
  /** What the drawer proposes for the item that was searched; the other items are filled in by hand. */
  const proposed = (l: RequestLine) =>
    source && l.item === search?.item && l.grade === search.grade
      ? { qty: String(Math.min(left(l), source.spare)), pool: l.pool || source.pool }
      : { qty: '', pool: '' };
  const chosen = open
    .map((line) => ({ line, ...(picked[line.id] ?? proposed(line)) }))
    .filter((x) => Number(x.qty) !== 0);
  // The wording is printed on the challan, so it is always Bangla. Several items: the server writes it.
  const only = chosen.length === 1 ? chosen[0] : undefined;
  const values = only &&
    request &&
    source && {
      dest: request.office.name_bn,
      destination: request.office.name_bn,
      source: source.office_name_bn,
      item: only.line.item_name_bn,
      qty: only.qty,
      uom: only.line.uom_bn,
    };
  const wording = !values
    ? ''
    : template // the wording of master settings
      ? template.replace(/\{(\w+)\}/g, (all, k: string) => values[k as keyof typeof values] ?? all)
      : t('order.wording', { lng: 'bn', ...values });
  const text = textEdit ?? localizeDigits(wording, 'bn');
  const submit = async () => {
    if (!source || !request) return;
    if (chosen.length === 0) {
      void message.error(t('order.noLine'));
      return;
    }
    try {
      await place.mutateAsync({
        request: request.id,
        source: source.office,
        lines: chosen.map((x) => ({
          request_line: x.line.id,
          qty: x.qty,
          ...(x.pool ? { pool: x.pool } : {}),
        })),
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
    <Drawer open={source !== null} onClose={onClose} title={t('order.title')} width={520}>
      {source && (
        <div className="br-transfer-order">
          <div>
            {t('order.from')}: <b>{bn ? source.office_name_bn : source.office_name_en}</b>
          </div>
          <label className="br-out-field">
            <span>{t('order.line')}</span>
            <Select
              aria-label={t('order.line')}
              value={request?.id}
              placeholder={t('order.pickLine')}
              onChange={(v) => {
                setRequestId(v);
                setPicked({});
                setTextEdit(null);
              }}
              options={options.map((r) => ({
                value: r.id,
                label: `${localizeDigits(r.no, i18n.language)} · ${bn ? r.office.name_bn : r.office.name_en}`,
              }))}
            />
          </label>
          <div className="br-out-field">
            <span>{t('order.lines')}</span>
            {open.map((l) => (
              <LineRow
                key={l.id}
                line={l}
                source={source.office}
                office={request?.office.key ?? ''}
                value={(picked[l.id] ?? proposed(l)).qty}
                onChange={(qty, pool) => setPicked({ ...picked, [l.id]: { qty, pool } })}
              />
            ))}
          </div>
          <label className="br-out-field">
            <span>{t('order.text')}</span>
            <Input.TextArea
              aria-label={t('order.text')}
              rows={4}
              placeholder={t('order.auto')}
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
          <Button type="primary" disabled={!request} loading={place.isPending} onClick={submit}>
            {t('order.place')}
          </Button>
        </div>
      )}
    </Drawer>
  );
}

/** One item of the request: how much is still needed, what this store can give, and how much to send. */
function LineRow(props: {
  line: RequestLine;
  source: string;
  office: string;
  value: string;
  onChange: (qty: string, pool: string) => void;
}) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { line: l } = props;
  const found = useFinder({
    item: l.item,
    grade: l.grade,
    qty: String(left(l)),
    ...(l.pool ? { pool: l.pool } : {}),
    for_office: props.office,
  });
  const here = found.data?.results.filter((r) => r.office === props.source) ?? [];
  const best = here.reduce<Source | undefined>(
    (a, b) => (a && a.spare >= b.spare ? a : b),
    undefined,
  );
  const name = i18n.language === 'bn' ? l.item_name_bn : l.item_name_en;
  const num = (v: number) => localizeDigits(v, i18n.language);
  return (
    <div className="br-transfer-line">
      <div>
        {l.item_code} · {name}
        <div className="br-out-hint">
          {t('order.needed', { left: num(left(l)), spare: num(Math.max(best?.spare ?? 0, 0)) })}{' '}
          <Unit code={l.uom} />
        </div>
      </div>
      <Input
        aria-label={t('order.qtyOf', { item: name })}
        value={props.value}
        onChange={(e) => props.onChange(e.target.value, l.pool || best?.pool || '')}
      />
    </div>
  );
}
