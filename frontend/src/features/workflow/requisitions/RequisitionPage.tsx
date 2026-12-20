import {
  Alert,
  App as AntApp,
  Button,
  Descriptions,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tag,
} from 'antd';
import type { TableColumnsType } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router';
import { ApiError } from '@/api/client';
import { errorText } from '@/api/errors';
import { useAttachments } from '@/api/files';
import { saveBlob } from '@/api/imports';
import { useIdempotencyKey } from '@/api/idempotency';
import { useMe } from '@/api/me';
import {
  OPEN_STATES,
  requisitionNote,
  useRequisition,
  useRequisitionActions,
  useSlots,
} from '@/api/requisitions';
import type { RequisitionDetail, RequisitionLine, RequisitionStep } from '@/api/requisitions';
import { useCan } from '@/auth/useCan';
import { ApprovalTimeline } from '@/components/ApprovalTimeline';
import { AttachmentList } from '@/components/AttachmentList';
import { AuditTrail } from '@/components/AuditTrail';
import { formatDateTime } from '@/components/datetime';
import { PageHead } from '@/components/PageHead';
import { EmptyState, ErrorState, LoadingState } from '@/components/states';
import { formatQty } from '@/i18n/decimal';
import { localizeDigits } from '@/i18n/digits';
import { formatDay, itemName } from '../../inventory/common';
import { amount, BADGE_COLORS, entitlementOf, STATE_COLORS } from './common';
import { RequisitionForm } from './RequisitionForm';

/** A new requisition, a draft of one's own, or one on its way. */
export default function RequisitionPage() {
  const { id } = useParams();
  const { t } = useTranslation('workflow');
  const can = useCan();
  const me = useMe();
  const found = useRequisition(id);

  if (!id) {
    return (
      <>
        <PageHead title={t('req.new')} note={t('req.note')} />
        {can('workflow.requisition.create') ? (
          <RequisitionForm />
        ) : (
          <div className="card">
            <EmptyState title={t('req.notAllowed')} />
          </div>
        )}
      </>
    );
  }
  if (found.isLoading) return <LoadingState />;
  if (found.isError || !found.data)
    return found.error instanceof ApiError && found.error.status === 404 ? (
      <ErrorState title={t('req.notFound')} />
    ) : (
      <ErrorState title={t('req.loadError')} onRetry={() => void found.refetch()} />
    );
  return <Detail requisition={found.data} mine={found.data.requester === me.data?.id} />;
}
export { RequisitionPage as Component };

function Detail({ requisition, mine }: { requisition: RequisitionDetail; mine: boolean }) {
  const { t, i18n } = useTranslation('workflow');
  const lang = i18n.language;
  const can = useCan();
  const { message } = AntApp.useApp();
  const { run } = useRequisitionActions();
  const idempotency = useIdempotencyKey();
  const [failure, setFailure] = useState<string>();
  const { state } = requisition;
  const open = OPEN_STATES.includes(state);
  const store = can('workflow.requisition.issue', requisition.warehouse);
  const draft = state === 'DRAFT' && mine;
  const unconfirmed = requisition.issues.some((i) => !i.confirmed_at && !i.reversed_at);
  const version = requisition.version;

  const act = (action: RequisitionStep, done: string) => {
    setFailure(undefined);
    run.mutate(
      { ...action, id: requisition.id, key: idempotency.key() },
      {
        onSuccess: () => {
          idempotency.renew();
          void message.success(t(done));
        },
        onError: (error) => {
          idempotency.renew();
          setFailure(errorText(error));
        },
      },
    );
  };

  const print = async () => {
    setFailure(undefined);
    try {
      const file = await requisitionNote(requisition.id);
      if (file) saveBlob(file, `${requisition.number}.pdf`);
    } catch (error) {
      setFailure(errorText(error));
    }
  };

  return (
    <>
      <PageHead
        title={`${requisition.number} · ${t(`req.states.${state}`)}`}
        note={requisition.purpose}
        actions={
          <Space wrap className="no-print">
            <Button onClick={() => void print()}>{t('req.print')}</Button>
            {open && store && (
              <Link to={`/requisitions/${requisition.id}/issue`}>
                <Button type="primary">{t('req.issue')}</Button>
              </Link>
            )}
            {mine &&
              can('workflow.requisition.create') &&
              (draft || open || state === 'PENDING_APPROVAL') && (
                <Button
                  danger
                  loading={run.isPending}
                  onClick={() => act({ step: 'cancel', version }, 'req.done.cancel')}
                >
                  {t('req.cancel')}
                </Button>
              )}
          </Space>
        }
      />
      {failure && <Alert type="error" showIcon title={failure} style={{ marginBottom: 12 }} />}
      {requisition.decision_comment && (
        <Alert
          type={state === 'REJECTED' ? 'error' : 'info'}
          showIcon
          title={requisition.decision_comment}
          style={{ marginBottom: 12 }}
        />
      )}
      {draft ? (
        <>
          <RequisitionForm key={version} requisition={requisition} />
          <div className="card">
            <AttachmentList ownerType="workflow.requisition" ownerId={requisition.id} />
          </div>
        </>
      ) : (
        <>
          <div className="card">
            <Descriptions
              size="small"
              column={{ xs: 1, sm: 2, lg: 3 }}
              items={[
                {
                  key: 'by',
                  label: t('req.requester'),
                  children: requisition.requester_name,
                },
                {
                  key: 'unit',
                  label: t('req.unit'),
                  children:
                    (lang === 'bn' && requisition.org_unit_name_bn) ||
                    requisition.org_unit_name_en ||
                    '—',
                },
                { key: 'store', label: t('req.store'), children: requisition.warehouse_code },
                {
                  key: 'state',
                  label: t('req.status'),
                  children: <Tag color={STATE_COLORS[state]}>{t(`req.states.${state}`)}</Tag>,
                },
                {
                  key: 'priority',
                  label: t('req.priority'),
                  children: t(`req.priorities.${requisition.priority}`),
                },
                {
                  key: 'when',
                  label: t('req.requiredBy'),
                  children: formatDay(requisition.required_by, lang),
                },
                ...(open && requisition.expires_at
                  ? [
                      {
                        key: 'expires',
                        label: t('req.collectBefore'),
                        children: formatDateTime(requisition.expires_at, lang),
                      },
                    ]
                  : []),
              ]}
            />
          </div>
          <Lines key={version} requisition={requisition} act={act} working={run.isPending} />
          {open && <Collection requisition={requisition} mine={mine} store={store} act={act} />}
          {requisition.issues.length > 0 && (
            <Issues
              requisition={requisition}
              mine={mine}
              store={store}
              unconfirmed={unconfirmed}
              act={act}
              working={run.isPending}
            />
          )}
          <div className="card">
            <AttachmentList ownerType="workflow.requisition" ownerId={requisition.id} />
          </div>
        </>
      )}
      <ApprovalTimeline
        documentType="requisition"
        documentId={requisition.id}
        warehouse={requisition.warehouse}
        version={version}
        isDraft={false} // a requisition is submitted with its own button
        submitPermission="workflow.requisition.create"
      />
      <AuditTrail objectType="workflow.requisition" objectId={requisition.id} />
    </>
  );
}

type Act = (action: RequisitionStep, done: string) => void;

/** The items, what the rules say about them, and for an approver what is to be approved. */
function Lines({
  requisition,
  act,
  working,
}: {
  requisition: RequisitionDetail;
  act: Act;
  working: boolean;
}) {
  const { t, i18n } = useTranslation('workflow');
  const lang = i18n.language;
  const [changed, setChanged] = useState<Record<string, string>>({});
  const decided = !['DRAFT', 'PENDING_APPROVAL'].includes(requisition.state);
  const trimmed = (value: string) => value.replace(/\.?0+$/, '') || '0';

  const columns: TableColumnsType<RequisitionLine> = [
    {
      title: t('req.item'),
      key: 'item',
      render: (_, l) => (
        <>
          <span className="mono">{l.item_code}</span> {itemName(l, lang)}
          {l.purpose && <div className="muted">{l.purpose}</div>}
        </>
      ),
    },
    {
      title: t('req.asked'),
      key: 'asked',
      align: 'right',
      render: (_, l) => amount(l.qty, lang, l.uom_code),
    },
    {
      title: t('req.available'),
      key: 'available',
      align: 'right',
      render: (_, l) => amount(l.available, lang, l.base_uom_code),
    },
    {
      title: t('req.entitlement'),
      key: 'entitlement',
      render: (_, l) => {
        const kind = entitlementOf(l);
        if (kind === 'none') return '—';
        const hit = l.entitlement.find((h) => h.over) ?? l.entitlement[0]!;
        return (
          <>
            <Tag color={BADGE_COLORS[kind]}>{t(`req.badge.${kind}`)}</Tag>
            <div className="muted">
              {t('req.used', {
                used: formatQty(hit.used, lang),
                allowed: formatQty(hit.allowed, lang),
                period: t(`req.periods.${hit.period}`),
              })}
            </div>
          </>
        );
      },
    },
    {
      title: t('req.approved'),
      key: 'approved',
      align: 'right',
      render: (_, l) =>
        requisition.may_adjust ? (
          <Input
            aria-label={t('req.approveQty', { item: l.item_code })}
            inputMode="decimal"
            style={{ width: 110 }}
            suffix={l.base_uom_code}
            value={changed[l.id] ?? trimmed(l.approved_base_qty)}
            onChange={(e) =>
              /^\d{0,12}(\.\d{0,6})?$/.test(e.target.value) &&
              setChanged((all) => ({ ...all, [l.id]: e.target.value }))
            }
          />
        ) : decided || requisition.state === 'PENDING_APPROVAL' ? (
          amount(l.approved_base_qty, lang, l.base_uom_code)
        ) : (
          '—'
        ),
    },
    {
      title: t('req.issued'),
      key: 'issued',
      align: 'right',
      render: (_, l) => amount(l.issued_base_qty, lang, l.base_uom_code),
    },
  ];
  const edits = Object.entries(changed).filter(([, qty]) => qty !== '');

  return (
    <div className="card stack">
      <Table<RequisitionLine>
        aria-label={t('req.items')}
        size="small"
        rowKey="id"
        columns={columns}
        dataSource={requisition.lines}
        pagination={false}
        scroll={{ x: 'max-content' }}
      />
      {requisition.may_adjust && (
        <div>
          <Button
            disabled={edits.length === 0}
            loading={working}
            onClick={() =>
              act(
                {
                  step: 'quantities',
                  body: { lines: edits.map(([line, qty]) => ({ line, qty })) },
                },
                'req.done.quantities',
              )
            }
          >
            {t('req.saveQuantities')}
          </Button>
          <div className="muted">{t('req.quantitiesNote')}</div>
        </div>
      )}
    </div>
  );
}

function Collection({
  requisition,
  mine,
  store,
  act,
}: {
  requisition: RequisitionDetail;
  mine: boolean;
  store: boolean;
  act: Act;
}) {
  const { t, i18n } = useTranslation('workflow');
  const lang = i18n.language;
  const slots = useSlots(requisition.warehouse);
  const [chosen, setChosen] = useState<string>();
  const when = (s: { starts_at: string; ends_at: string }) =>
    `${formatDateTime(s.starts_at, lang)} – ${formatDateTime(s.ends_at, lang)}`;
  const { slot } = requisition;

  return (
    <section className="card stack" aria-label={t('req.collection')}>
      <h3>{t('req.collection')}</h3>
      <div>{slot ? t('req.slotChosen', { when: when(slot) }) : t('req.noSlot')}</div>
      {(mine || store) &&
        (slots.isError ? (
          <ErrorState title={t('req.loadError')} onRetry={() => void slots.refetch()} />
        ) : slots.data && slots.data.results.length === 0 ? (
          <div className="muted">{t('req.noSlots')}</div>
        ) : (
          <Space wrap>
            <Select
              aria-label={t('req.chooseSlot')}
              placeholder={t('req.chooseSlot')}
              style={{ minWidth: 260 }}
              loading={slots.isLoading}
              value={chosen}
              onChange={setChosen}
              options={slots.data?.results.map((s) => ({
                value: s.id,
                label: when(s),
                disabled: (s.taken ?? 0) >= s.capacity && s.id !== slot?.id,
              }))}
            />
            <Button
              disabled={!chosen}
              onClick={() => act({ step: 'slot', body: { slot: chosen! } }, 'req.done.slot')}
            >
              {t('req.setSlot')}
            </Button>
          </Space>
        ))}
    </section>
  );
}

/** What has left the store, and the confirmation that it arrived. */
function Issues({
  requisition,
  mine,
  store,
  unconfirmed,
  act,
  working,
}: {
  requisition: RequisitionDetail;
  mine: boolean;
  store: boolean;
  unconfirmed: boolean;
  act: Act;
  working: boolean;
}) {
  const { t, i18n } = useTranslation('workflow');
  const lang = i18n.language;
  const can = useCan();
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState('');
  const [attachment, setAttachment] = useState<string>();
  const files = useAttachments(
    'workflow.requisition',
    requisition.id,
    open && can('files.attachment.view'),
  );

  return (
    <section className="card stack" aria-label={t('req.issues')}>
      <h3>{t('req.issues')}</h3>
      {requisition.issues.map((issue) => (
        <div key={issue.id}>
          <Link className="mono" to={`/stock/transactions/${issue.transaction}`}>
            {issue.number}
          </Link>{' '}
          · {formatDateTime(issue.issued_at, lang)} · {issue.issued_by_name}{' '}
          {issue.reversed_at ? (
            <Tag color="error">{t('req.reversed')}</Tag>
          ) : issue.confirmed_at ? (
            <Tag color="success">{t(`req.received.${issue.method || 'CODE'}`)}</Tag>
          ) : (
            <Tag color="warning">{t('req.notConfirmed')}</Tag>
          )}
        </div>
      ))}
      {unconfirmed && (
        <Space wrap>
          {mine && (
            <Button
              type="primary"
              loading={working}
              onClick={() => act({ step: 'handover', body: {} }, 'req.done.handover')}
            >
              {t('req.confirmMine')}
            </Button>
          )}
          {store && !mine && (
            <Button onClick={() => act({ step: 'handover-code' }, 'req.done.code')}>
              {t('req.sendCode')}
            </Button>
          )}
          {(store || mine) && <Button onClick={() => setOpen(true)}>{t('req.enterCode')}</Button>}
        </Space>
      )}
      <Modal
        open={open}
        title={t('req.enterCode')}
        okText={t('req.confirm')}
        cancelText={t('cancel', { ns: 'common' })}
        confirmLoading={working}
        okButtonProps={{
          disabled: !attachment && localizeDigits(code, 'en').trim().length !== 6,
        }}
        onCancel={() => setOpen(false)}
        onOk={() => {
          act(
            { step: 'handover', body: attachment ? { attachment } : { code: code.trim() } },
            'req.done.handover',
          );
          setOpen(false);
          setCode('');
          setAttachment(undefined);
        }}
      >
        <label htmlFor="handover-code">{t('req.code')}</label>
        <Input
          id="handover-code"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
        />
        {files.data && files.data.results.length > 0 && (
          <Select
            aria-label={t('req.orFile')}
            placeholder={t('req.orFile')}
            allowClear
            style={{ width: '100%', marginTop: 12 }}
            value={attachment}
            onChange={setAttachment}
            options={files.data.results.map((f) => ({ value: f.id, label: f.original_name }))}
          />
        )}
      </Modal>
    </section>
  );
}
