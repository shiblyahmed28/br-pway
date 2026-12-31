import { App as AntApp, Button, Input, Tag } from 'antd';
import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useSearchParams } from 'react-router';
import {
  useAskStores,
  usePassOn,
  useRejectRequest,
  useTransferOrders,
  useTransferRequests,
  type RequestLine,
  type Source,
  type TransferRequest,
} from '@/api/brTransfer';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { BR_TRANSFER_NS, registerBrTransferStrings } from './i18n';
import { FinderCard, type Search } from './FinderCard';
import { OrderDrawer } from './OrderDrawer';
import { RequestForm } from './RequestForm';
import '../br-store/br-store.css';

registerBrTransferStrings();

const STRIP = ['1', '2', '3', '4', '5', '6'];
// Which strip step each stage is at, so the card shows where the live transfers are.
const STEP_OF: Record<string, number> = {
  ORDERED: 3,
  READY: 3,
  WAITING_DISPATCH: 3,
  IN_TRANSIT: 4,
  INSPECTION: 5,
  RECEIVED: 6,
  SHORTAGE: 6,
  RETURNED: 6,
  CLOSED: 6,
};

const isOpen = (r: TransferRequest) => r.status === 'OPEN' || r.status === 'PARTLY_ORDERED';

/** Store-to-store transfer: the workflow strip, the finder, the requests and the active transfers. */
export default function TransferPage() {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const [params] = useSearchParams();
  const requests = useTransferRequests();
  const orders = useTransferOrders();
  const reject = useRejectRequest();
  const passOn = usePassOn();
  const [form, setForm] = useState(params.has('item'));
  const [pick, setPick] = useState<{ source: Source; search: Search; template: string } | null>(
    null,
  );
  const [find, setFind] = useState<(Partial<Search> & { key: number }) | null>(null);
  const finder = useRef<HTMLDivElement>(null);
  const [why, setWhy] = useState<Record<string, string>>({});
  const bn = i18n.language === 'bn';
  const num = (v: number) => localizeDigits(v, i18n.language);
  const canOrder = can('br.transfer.order');
  const askStores = useAskStores(canOrder);
  // an officer asks only for a store that is not live: a live one asks for itself
  const canAsk = can('br.transfer.request') || (canOrder && (askStores.data?.length ?? 0) > 0);
  const open = (requests.data?.results ?? []).filter(isOpen);
  const offices = [
    ...new Map(
      open.map((r) => [
        r.office.key,
        { key: r.office.key, label: bn ? r.office.name_bn : r.office.name_en },
      ]),
    ).values(),
  ];
  const current = Math.max(0, ...(orders.data?.results ?? []).map((o) => STEP_OF[o.stage] ?? 0));
  /** Fill the finder from a request line and look at once: nothing to type again. */
  const findStock = (r: TransferRequest, l: RequestLine) => {
    setFind((before) => ({
      key: (before?.key ?? 0) + 1, // a new search each time, also for the same line
      item: l.item,
      grade: l.grade,
      pool: l.pool,
      qty: String(l.qty_needed - l.qty_ordered),
      office: r.office.key,
    }));
    finder.current?.scrollIntoView?.({ behavior: 'smooth' });
  };
  const rejectIt = async (id: string) => {
    try {
      await reject.mutateAsync({ id, reason: why[id] ?? '' });
      void message.success(t('requests.rejected'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const sendOn = async (id: string) => {
    try {
      await passOn.mutateAsync({ id });
      void message.success(t('requests.passed'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const nameOf = (o: { name_bn: string; name_en: string }) => (bn ? o.name_bn : o.name_en);
  return (
    <div className="br-page br-out">
      <h1>{t('title')}</h1>
      <p>{t('subtitle')}</p>
      {canAsk && (
        <Button type="primary" onClick={() => setForm(true)}>
          {t('request')}
        </Button>
      )}
      <div className="br-steps">
        {STRIP.map((n, i) => (
          <div
            key={n}
            className={`br-step ${i + 1 < current ? 'done' : i + 1 === current ? 'cur' : ''}`}
          >
            <span className="n">{localizeDigits(i + 1, i18n.language)}</span>
            <span>
              <b>{t(`strip.${n}`)}</b>
              <div className="br-out-hint">{t(`strip.${n}d`)}</div>
            </span>
          </div>
        ))}
      </div>
      {canOrder && (
        <div ref={finder}>
          <FinderCard
            key={find?.key}
            offices={offices}
            canOrder
            initial={find ?? undefined}
            onOrder={(source, search, template) => setPick({ source, search, template })}
          />
        </div>
      )}
      <section className="br-out-card">
        <h3>{t('requests.title')}</h3>
        {(requests.data?.results.length ?? 0) === 0 ? (
          <p className="br-out-hint">{t('requests.none')}</p>
        ) : (
          <table className="br-table">
            <tbody>
              {requests.data?.results.map((r) => (
                <tr key={r.id}>
                  <td>{localizeDigits(r.no, i18n.language)}</td>
                  <td>{bn ? r.office.name_bn : r.office.name_en}</td>
                  <td>
                    {r.lines.map((l) => (
                      <div key={l.id}>
                        {l.item_code} · {bn ? l.item_name_bn : l.item_name_en} ·{' '}
                        {t('requests.needed', {
                          qty: num(l.qty_needed),
                          ordered: num(l.qty_ordered),
                        })}{' '}
                        {canOrder && isOpen(r) && l.qty_ordered < l.qty_needed && (
                          <Button size="small" onClick={() => findStock(r, l)}>
                            {t('requests.find')}
                          </Button>
                        )}
                      </div>
                    ))}
                  </td>
                  <td>{r.reason}</td>
                  <td>
                    <Tag>{t(`status.${r.status}`)}</Tag>
                    {r.asked && (
                      <div className="br-out-hint">
                        {t('requests.asked', {
                          posts: r.asked.posts.join('/'),
                          office: nameOf(r.asked),
                        })}
                      </div>
                    )}
                  </td>
                  <td>
                    {r.next && (
                      <Button
                        size="small"
                        loading={passOn.isPending}
                        onClick={() => void sendOn(r.id)}
                      >
                        {t('requests.passOn', { office: nameOf(r.next) })}
                      </Button>
                    )}
                    {canOrder && isOpen(r) && (
                      <>
                        <Input
                          size="small"
                          aria-label={t('requests.rejectWhy')}
                          placeholder={t('requests.rejectWhy')}
                          value={why[r.id] ?? ''}
                          onChange={(e) => setWhy({ ...why, [r.id]: e.target.value })}
                        />
                        <Button size="small" danger onClick={() => void rejectIt(r.id)}>
                          {t('requests.reject')}
                        </Button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <section className="br-out-card">
        <h3>{t('active.title')}</h3>
        {(orders.data?.results.length ?? 0) === 0 && (
          <p className="br-out-hint">{t('active.none')}</p>
        )}
        {(orders.data?.results.length ?? 0) > 0 && (
          <table className="br-table">
            <thead>
              <tr>
                <th>{t('active.no')}</th>
                <th>{t('active.route')}</th>
                <th>{t('requests.lines')}</th>
                <th>{t('requests.status')}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {orders.data?.results.map((o) => (
                <tr key={o.id}>
                  <td>
                    <b>{localizeDigits(o.challan_no || o.order_no || o.number, i18n.language)}</b>
                  </td>
                  <td>
                    {nameOf(o.source)} → {nameOf(o.destination)}
                  </td>
                  <td>
                    {o.lines.map((l) => (
                      <div key={l.id}>
                        {bn ? l.item_name_bn : l.item_name_en} × {num(l.qty)}
                      </div>
                    ))}
                  </td>
                  <td>
                    <Tag>{t(`stage.${o.stage}`)}</Tag>
                  </td>
                  <td>
                    <Link to={`/br/transfer/${o.id}`}>{t('active.open')}</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      {form && (
        <RequestForm
          open
          prefill={{
            office: params.get('office') ?? undefined,
            reason: params.get('reason') ?? undefined,
            requisition_ref: params.get('requisition') ?? undefined,
            item: params.get('item') ?? undefined,
            qty: params.get('qty') ?? undefined,
          }}
          onClose={() => setForm(false)}
        />
      )}
      {pick && (
        <OrderDrawer
          key={pick.source.office}
          source={pick.source}
          search={pick.search}
          template={pick.template}
          requests={open}
          onClose={() => setPick(null)}
        />
      )}
    </div>
  );
}
