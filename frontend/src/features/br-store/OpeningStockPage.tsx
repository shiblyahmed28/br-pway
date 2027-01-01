import { Unit } from '@/components/ui/Qty';
import {
  Alert,
  App as AntApp,
  Button,
  Input,
  Modal,
  Select,
  Switch,
  Table,
  Tabs,
  Tag,
  Upload,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { QtyField } from '@/components/QtyField';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  downloadOpeningTemplate,
  useImportOpening,
  useOpening,
  useOpeningAction,
  useOpeningGrid,
  useOpeningOffices,
  useSaveOpeningLines,
} from '@/api/brOpening';
import type { GridItem, ImportReport, LineInput, OpeningDetail } from '@/api/brOpening';
import { errorText } from '@/api/errors';
import { AttachmentList } from '@/components/AttachmentList';
import { LoadingState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { PoolChip } from '@/features/br-items/PoolChip';
import { POOLS } from '@/features/br-items/poolColors';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import './br-store.css';

registerBrStoreStrings();

const GRADES = ['NEW', 'SH', 'US'] as const;
type Grade = (typeof GRADES)[number];
type RowEdit = Partial<Record<Grade | 'rate', string>>;
interface Row {
  key: string;
  item: GridItem;
  pool: string;
}

const STEP_OF: Record<string, number> = { NONE: 0, DRAFT: 0, SUBMITTED: 1, APPROVED: 1, LOCKED: 2 };

/** Opening stock of one store (docs/mockup/theme.html#opening): the stepper, the grid and Excel tabs, the progress,
 *  submit for the store, approve or send back for the approver. A locked session is read-only. */
export default function OpeningStockPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const offices = useOpeningOffices();
  const [picked, setPicked] = useState<string | undefined>();
  const office = picked ?? offices.data?.[0]?.office;
  const session = useOpening(office);
  const [q, setQ] = useState('');
  const [pool, setPool] = useState('');
  const [page, setPage] = useState(1);
  const grid = useOpeningGrid(office, q, pool, page);
  const save = useSaveOpeningLines(office ?? '');
  const submit = useOpeningAction(office ?? '', 'submit');
  const approve = useOpeningAction(office ?? '', 'approve');
  const sendBack = useOpeningAction(office ?? '', 'send-back');
  const upload = useImportOpening(office ?? '');
  const [edits, setEdits] = useState<Record<string, RowEdit>>({});
  const [backOpen, setBackOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [checkOnly, setCheckOnly] = useState(false);
  const [report, setReport] = useState<ImportReport | null>(null);
  const num = (n: number | string) => localizeDigits(n, i18n.language);
  const fail = (error: unknown) => void message.error(errorText(error));

  const data = session.data;
  const status = data?.status ?? 'NONE';
  const editable = Boolean(data?.can_enter) && (status === 'NONE' || status === 'DRAFT');
  const saved = new Map(data?.lines.map((l) => [`${l.item}|${l.pool}|${l.grade}`, l]) ?? []);
  const cell = (row: Row, field: Grade | 'rate'): string => {
    const edit = edits[row.key]?.[field];
    if (edit !== undefined) return edit;
    if (field === 'rate') {
      const hit = GRADES.map((g) => saved.get(`${row.item.id}|${row.pool}|${g}`)).find(
        (l) => l?.unit_rate != null,
      );
      return hit?.unit_rate ?? '';
    }
    const qty = saved.get(`${row.item.id}|${row.pool}|${field}`)?.qty;
    return qty === undefined ? '' : String(Number(qty));
  };
  const shown = (text: string) => localizeDigits(text, i18n.language);
  const set = (row: Row, field: Grade | 'rate', value: string) =>
    setEdits((cur) => ({ ...cur, [row.key]: { ...cur[row.key], [field]: value } }));

  const rows: Row[] = (grid.data?.results ?? []).flatMap((item) =>
    item.pools
      .filter((p) => !pool || p === pool)
      .map((p) => ({ key: `${item.id}|${p}`, item, pool: p })),
  );

  const lines = (): LineInput[] =>
    Object.entries(edits).flatMap(([key, edit]) => {
      const [item, p] = key.split('|') as [string, string];
      const row = { key, item: { id: item } as GridItem, pool: p };
      const rate = cell(row, 'rate').trim();
      return GRADES.filter((g) => edit[g] !== undefined || edit.rate !== undefined).map((g) => {
        const qty = cell(row, g).trim();
        return { item, pool: p, grade: g, qty: qty === '' ? null : qty, unit_rate: rate || null };
      });
    });

  const saveDraft = async (): Promise<boolean> => {
    if (!office) return false;
    try {
      if (Object.keys(edits).length > 0) await save.mutateAsync(lines());
      setEdits({});
      return true;
    } catch (error) {
      fail(error);
      return false;
    }
  };

  const columns: ColumnsType<Row> = [
    {
      title: t('opening.col.item'),
      render: (_: unknown, row) => (
        <div>
          {i18n.language === 'bn' ? row.item.name_bn : row.item.name_en || row.item.name_bn}
          <div className="br-muted-small">{row.item.code}</div>
        </div>
      ),
    },
    { title: t('opening.col.pool'), render: (_: unknown, row) => <PoolChip code={row.pool} /> },
    {
      title: t('opening.col.unit'),
      render: (_: unknown, row) => <Unit code={row.item.unit} />,
    },
    ...GRADES.map((g) => ({
      title: t(`opening.grade.${g}`),
      align: 'right' as const,
      render: (_: unknown, row: Row) => (
        <QtyField
          style={{ width: 110, textAlign: 'right' }}
          disabled={!editable}
          uom={row.item.ft_in ? row.item.unit : undefined}
          value={shown(cell(row, g))}
          placeholder={row.item.ft_in ? t('opening.ftIn') : ''}
          aria-label={`${t(`opening.grade.${g}`)} ${row.item.code} ${row.pool}`}
          onChange={(v) => set(row, g, v)}
        />
      ),
    })),
    {
      title: t('opening.col.rate'),
      align: 'right',
      render: (_: unknown, row) => (
        <Input
          style={{ width: 110, textAlign: 'right' }}
          disabled={!editable}
          value={shown(cell(row, 'rate'))}
          aria-label={`${t('opening.col.rate')} ${row.item.code} ${row.pool}`}
          onChange={(e) => set(row, 'rate', e.target.value)}
        />
      ),
    },
  ];

  const steps = [t('opening.step.draft'), t('opening.step.approval'), t('opening.step.locked')];
  const current = STEP_OF[status] ?? 0;
  const progress = grid.data?.progress;
  const percent = progress && progress.total > 0 ? (progress.filled / progress.total) * 100 : 0;

  const onUpload = (file: File) => {
    upload.mutate({ file, checkOnly }, { onSuccess: (r) => setReport(r), onError: fail });
    return false;
  };

  if (offices.isLoading) return <LoadingState />;
  if (offices.isError) return <Alert type="error" showIcon message={errorText(offices.error)} />;
  if (!office) return <p className="br-cleanup-empty">{t('opening.noOffice')}</p>;
  return (
    <div className="br-page">
      <h1>{t('opening.title')}</h1>
      <p>{t('opening.subtitle')}</p>
      {(offices.data?.length ?? 0) > 1 ? (
        <Select
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 300 }}
          value={office}
          aria-label={t('opening.office')}
          onChange={(v) => {
            setPicked(v);
            setEdits({});
            setPage(1);
          }}
          options={(offices.data ?? []).map((o) => ({
            value: o.office,
            label: `${i18n.language === 'bn' ? o.name_bn : o.name_en} · ${t(`opening.status.${o.status}`)}`,
          }))}
        />
      ) : null}
      <div className="br-steps" aria-label={t('opening.stepper')}>
        {steps.map((label, i) => (
          <div
            key={label}
            className={`br-step ${i < current ? 'done' : i === current ? 'cur' : ''}`}
          >
            <span className="n">{i < current ? '✓' : num(i + 1)}</span>
            <span>{label}</span>
          </div>
        ))}
        <Tag color={status === 'LOCKED' ? 'blue' : status === 'SUBMITTED' ? 'blue' : 'default'}>
          {t(`opening.status.${status}`)}
        </Tag>
      </div>
      {data?.send_back_note && status === 'DRAFT' ? (
        <Alert
          className="br-opening-note"
          type="warning"
          showIcon
          message={t('opening.sentBack')}
          description={data.send_back_note}
        />
      ) : null}
      {status === 'LOCKED' ? (
        <Alert
          className="br-opening-note"
          type="success"
          showIcon
          message={t('opening.lockedNote')}
        />
      ) : null}
      <Tabs
        items={[
          {
            key: 'screen',
            label: t('opening.tab.screen'),
            children: (
              <>
                <div className="br-cleanup-bar">
                  <Select
                    allowClear
                    style={{ minWidth: 180 }}
                    placeholder={t('opening.pool')}
                    aria-label={t('opening.pool')}
                    onChange={(v: string | undefined) => {
                      setPool(v ?? '');
                      setPage(1);
                    }}
                    options={POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) }))}
                  />
                  <Input.Search
                    allowClear
                    style={{ maxWidth: 280 }}
                    placeholder={t('opening.search')}
                    aria-label={t('opening.search')}
                    onSearch={(v) => {
                      setQ(v);
                      setPage(1);
                    }}
                  />
                  <span className="br-cleanup-spacer" />
                  <div className="br-progress">
                    {progress
                      ? t('opening.progress', {
                          filled: num(progress.filled),
                          total: num(progress.total),
                        })
                      : ''}
                    <div className="bar">
                      <i style={{ width: `${percent}%` }} />
                    </div>
                  </div>
                </div>
                {(grid.isError || session.isError) && (
                  <Alert type="error" showIcon message={errorText(grid.error ?? session.error)} />
                )}
                <Table<Row>
                  size="small"
                  rowKey="key"
                  columns={columns}
                  dataSource={rows}
                  loading={grid.isFetching}
                  scroll={{ x: 'max-content' }}
                  locale={{ emptyText: t('opening.empty') }}
                  pagination={{
                    current: page,
                    pageSize: 25,
                    total: grid.data?.count ?? 0,
                    showSizeChanger: false,
                    onChange: setPage,
                  }}
                />
              </>
            ),
          },
          {
            key: 'excel',
            label: t('opening.tab.excel'),
            children: (
              <div>
                <p>{t('opening.excelHelp')}</p>
                <div className="br-cleanup-bar">
                  <Button
                    onClick={() =>
                      void downloadOpeningTemplate(office, office.split('-').pop() ?? '')
                    }
                  >
                    {t('opening.template')}
                  </Button>
                  <label className="br-cleanup-switch">
                    <Switch
                      checked={checkOnly}
                      onChange={setCheckOnly}
                      aria-label={t('opening.checkOnly')}
                    />{' '}
                    {t('opening.checkOnly')}
                  </label>
                  <Upload
                    accept=".xlsx"
                    showUploadList={false}
                    beforeUpload={onUpload}
                    disabled={!editable}
                  >
                    <Button type="primary" disabled={!editable} loading={upload.isPending}>
                      {t('opening.upload')}
                    </Button>
                  </Upload>
                </div>
                {report ? <ReportView report={report} /> : null}
              </div>
            ),
          },
        ]}
      />
      {data?.id ? (
        <section>
          <h2 className="br-drawer-section">{t('opening.papers')}</h2>
          <AttachmentList ownerType="br_items.openingsession" ownerId={data.id} />
        </section>
      ) : null}
      <ActionBar
        data={data}
        editable={editable}
        busy={save.isPending || submit.isPending || approve.isPending}
        dirty={Object.keys(edits).length > 0}
        onSave={() => void saveDraft().then((ok) => ok && void message.success(t('opening.saved')))}
        onSubmit={() =>
          void saveDraft().then(
            (ok) =>
              ok &&
              submit.mutate(undefined, {
                onSuccess: () => void message.success(t('opening.submitted')),
                onError: fail,
              }),
          )
        }
        onApprove={() =>
          approve.mutate(undefined, {
            onSuccess: () => void message.success(t('opening.approved')),
            onError: fail,
          })
        }
        onSendBack={() => setBackOpen(true)}
      />
      <Modal
        open={backOpen}
        title={t('opening.sendBackTitle')}
        okText={t('opening.sendBack')}
        okButtonProps={{ disabled: !reason.trim() }}
        onCancel={() => setBackOpen(false)}
        onOk={() =>
          sendBack.mutate(reason, {
            onSuccess: () => {
              setBackOpen(false);
              setReason('');
              void message.success(t('opening.sentBackDone'));
            },
            onError: fail,
          })
        }
      >
        <Input.TextArea
          rows={3}
          value={reason}
          aria-label={t('opening.reason')}
          placeholder={t('opening.reason')}
          onChange={(e) => setReason(e.target.value)}
        />
      </Modal>
    </div>
  );
}

function ActionBar(props: {
  data: OpeningDetail | undefined;
  editable: boolean;
  busy: boolean;
  dirty: boolean;
  onSave: () => void;
  onSubmit: () => void;
  onApprove: () => void;
  onSendBack: () => void;
}) {
  const { t } = useTranslation(BR_STORE_NS);
  const { data } = props;
  const waitingOnMe = data?.status === 'SUBMITTED' && data.approval?.waiting_on_me;
  return (
    <div className="br-opening-actions">
      {props.editable ? (
        <>
          <Button onClick={props.onSave} disabled={!props.dirty} loading={props.busy}>
            {t('opening.saveDraft')}
          </Button>
          <Button type="primary" onClick={props.onSubmit} loading={props.busy}>
            {t('opening.submit')}
          </Button>
        </>
      ) : null}
      {waitingOnMe ? (
        <>
          <Button onClick={props.onSendBack}>{t('opening.sendBack')}</Button>
          <Button type="primary" onClick={props.onApprove} loading={props.busy}>
            {t('opening.approve')}
          </Button>
        </>
      ) : null}
    </div>
  );
}

function ReportView({ report }: { report: ImportReport }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  return (
    <div>
      <Alert
        type={report.errors.length > 0 ? 'error' : 'success'}
        showIcon
        message={
          report.errors.length > 0
            ? t('opening.report.errors', { n: localizeDigits(report.errors.length, i18n.language) })
            : report.saved
              ? t('opening.report.saved', { n: localizeDigits(report.filled, i18n.language) })
              : t('opening.report.ok', { n: localizeDigits(report.filled, i18n.language) })
        }
      />
      {report.errors.length > 0 ? (
        <Table
          size="small"
          rowKey={(e) => `${e.row}-${e.field}-${e.code}`}
          pagination={{ pageSize: 20, showSizeChanger: false }}
          dataSource={report.errors}
          columns={[
            {
              title: t('opening.report.row'),
              dataIndex: 'row',
              render: (n: number | null) => (n === null ? '' : localizeDigits(n, i18n.language)),
            },
            { title: t('opening.report.field'), dataIndex: 'field' },
            {
              title: t('opening.report.problem'),
              render: (_: unknown, e) => (bn ? e.message_bn : e.message),
            },
          ]}
        />
      ) : null}
    </div>
  );
}
