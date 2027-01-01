import { Qty } from '@/components/ui/Qty';
import { App as AntApp, Button, Drawer, Popconfirm, Select, Table, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import {
  printReceipt,
  useCancelReceipt,
  useReceipt,
  useReceipts,
  type ReceiptRow,
} from '@/api/brStockIn';
import { errorText } from '@/api/errors';
import { formatDay } from '@/features/br-common/date';
import { PaperList } from '@/features/br-common/PaperList';
import { SourceBatches } from './SourceBatches';
import { ReversalButton } from './returns/ReversalButton';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import './br-store.css';

registerBrStoreStrings();

const STAGES = ['DRAFT', 'WAITING_INCHARGE', 'POSTED', 'REVERSED', 'REJECTED', 'CANCELLED'];

/** Stock in: the receipts of the store (list, detail with lines and papers, print of the Bangla receipt). */
export default function ReceiptsPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const [stage, setStage] = useState<string | undefined>();
  const [open, setOpen] = useState<string | undefined>();
  const list = useReceipts(stage);
  const one = useReceipt(open);
  const cancel = useCancelReceipt();
  const bn = i18n.language === 'bn';
  const print = async (row: { id: string; number: string }) => {
    try {
      await printReceipt(row.id, row.number);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div className="br-page br-out">
      <h1>{t('in.list.title')}</h1>
      <p>
        <Link to="/br/in">{t('in.list.new')}</Link>
      </p>
      <Select
        allowClear
        aria-label={t('in.list.status')}
        placeholder={t('in.list.status')}
        style={{ minWidth: 240, marginBottom: 12 }}
        value={stage}
        onChange={setStage}
        options={STAGES.map((s) => ({ value: s, label: t(`in.stage.${s}`) }))}
      />
      <Table<ReceiptRow>
        rowKey="id"
        loading={list.isLoading}
        dataSource={list.data?.results ?? []}
        pagination={false}
        columns={[
          { title: t('in.list.number'), dataIndex: 'number', render: (v: string) => v || '—' },
          { title: t('in.list.kind'), dataIndex: 'kind', render: (v: string) => t(`in.kind.${v}`) },
          {
            title: t('in.list.date'),
            dataIndex: 'received_on',
            render: (v: string, row) => (
              <>
                {formatDay(v, i18n.language)}
                {row.late_remark.bn && <div>{bn ? row.late_remark.bn : row.late_remark.en}</div>}
              </>
            ),
          },
          { title: t('in.list.from'), dataIndex: 'from_whom' },
          {
            title: t('in.list.status'),
            dataIndex: 'stage',
            render: (v: string, row) => (
              <>
                <Tag>{t(`in.stage.${v}`)}</Tag>
                {v === 'DRAFT' && row.note && (
                  <div>{t('out.open.reason', { reason: row.note })}</div>
                )}
              </>
            ),
          },
          {
            title: '',
            render: (_: unknown, row: ReceiptRow) => (
              <>
                <Button type="link" onClick={() => setOpen(row.id)}>
                  {t('in.list.open')}
                </Button>
                {row.stage === 'DRAFT' && (
                  <>
                    <Link to={`/br/in?paper=${row.id}`}>{t('out.open.correct')}</Link>
                    <Popconfirm title={t('in.list.sure')} onConfirm={() => cancel.mutate(row.id)}>
                      <Button type="link" danger disabled={cancel.isPending}>
                        {t('out.open.cancel')}
                      </Button>
                    </Popconfirm>
                  </>
                )}
                {['POSTED', 'REVERSED'].includes(row.stage) && (
                  <>
                    <Button type="link" onClick={() => void print(row)}>
                      {t('in.list.print')}
                    </Button>
                    <ReversalButton
                      kind="stock_in"
                      paper={row.id}
                      number={row.number}
                      reversal={row.reversal}
                    />
                  </>
                )}
              </>
            ),
          },
        ]}
      />
      <SourceBatches />
      <Drawer
        open={Boolean(open)}
        onClose={() => setOpen(undefined)}
        width={640}
        title={one.data?.number || t('in.list.title')}
      >
        {one.data && (
          <>
            <p>
              {t('in.list.from')}: {one.data.from_whom} · {t('in.list.voucher')}:{' '}
              {one.data.voucher_no || '—'}
              {one.data.pr_ref ? ` · ${t('in.header.prRef')}: ${one.data.pr_ref}` : ''}
            </p>
            <p>
              {t('in.header.receivedOn')}: {formatDay(one.data.received_on, i18n.language)}
              {one.data.late_reason ? ` · ${t('late.reason')}: ${one.data.late_reason}` : ''}
            </p>
            <Table
              rowKey="line_no"
              pagination={false}
              size="small"
              dataSource={one.data.lines}
              columns={[
                {
                  title: t('in.list.item'),
                  render: (_: unknown, l) =>
                    `${l.item_code} · ${bn ? l.item_name_bn : l.item_name_en}`,
                },
                {
                  title: t('in.list.qty'),
                  render: (_: unknown, l) => <Qty value={l.qty} unit={l.uom} />,
                },
                { title: t('in.list.pool'), render: (_: unknown, l) => `${l.pool}/${l.grade}` },
              ]}
            />
            <h4>{t('in.list.papers')}</h4>
            <PaperList papers={one.data.attachments} />
          </>
        )}
      </Drawer>
    </div>
  );
}
