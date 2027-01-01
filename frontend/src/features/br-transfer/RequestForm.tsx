import { DateField } from '@/components/ui/DateField';
import { App as AntApp, Button, Input, Modal, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { errorText } from '@/api/errors';
import { useAskStores, useCreateRequest } from '@/api/brTransfer';
import { BR_TRANSFER_NS } from './i18n';
import { GRADES, ItemSelect } from './ItemSelect';

interface Row {
  item: string;
  grade: string;
  qty: string;
}
export interface RequestPrefill {
  office?: string;
  reason?: string;
  requisition_ref?: string;
  item?: string;
  grade?: string;
  qty?: string;
}

/** What a store lacks and why, by the store itself, or by its officer while it is not live. Opened empty, or prefilled from a short requisition line. */
export function RequestForm({
  open,
  prefill,
  onClose,
}: {
  open: boolean;
  prefill?: RequestPrefill;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const stores = useAskStores();
  const create = useCreateRequest();
  const bn = i18n.language === 'bn';
  const [office, setOffice] = useState<string | undefined>(prefill?.office);
  const [reason, setReason] = useState(prefill?.reason ?? '');
  const [needed, setNeeded] = useState('');
  const [rows, setRows] = useState<Row[]>([
    { item: prefill?.item ?? '', grade: prefill?.grade ?? 'NEW', qty: prefill?.qty ?? '' },
  ]);
  const store = office ?? stores.data?.[0]?.key;
  const chosen = stores.data?.find((s) => s.key === store);
  const patch = (i: number, part: Partial<Row>) =>
    setRows((r) => r.map((x, n) => (n === i ? { ...x, ...part } : x)));
  const send = async () => {
    const lines = rows.filter((r) => r.item && r.qty);
    if (!store || !reason.trim() || lines.length === 0) {
      void message.error(t('form.required'));
      return;
    }
    try {
      await create.mutateAsync({
        office: store,
        reason,
        needed_by: needed || null,
        requisition_ref: prefill?.requisition_ref ?? '',
        lines,
      });
      void message.success(t(chosen?.live === false ? 'form.written' : 'form.sent'));
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <Modal
      open={open}
      onCancel={onClose}
      title={t('form.title')}
      footer={null}
      width={720}
      destroyOnHidden
    >
      <div className="br-out-grid">
        <label className="br-out-field">
          <span>{t('form.office')}</span>
          <Select
            aria-label={t('form.office')}
            value={store}
            onChange={setOffice}
            options={stores.data?.map((s) => ({ value: s.key, label: bn ? s.name_bn : s.name_en }))}
          />
          {chosen?.live === false && <span className="br-out-hint">{t('form.notLive')}</span>}
        </label>
        <label className="br-out-field">
          <span>{t('form.reason')}</span>
          <Input
            aria-label={t('form.reason')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
        <label className="br-out-field">
          <span>{t('form.neededBy')}</span>
          <DateField
            allowClear
            aria-label={t('form.neededBy')}
            value={needed}
            onChange={setNeeded}
          />
        </label>
      </div>
      <div className="br-transfer-ask">
        {rows.map((row, i) => (
          <div key={i} className="br-transfer-ask-row">
            <ItemSelect
              label={t('form.item')}
              value={row.item || undefined}
              onChange={(item) => patch(i, { item })}
            />
            <Select
              aria-label={t('form.grade')}
              value={row.grade}
              onChange={(grade) => patch(i, { grade })}
              options={GRADES.map((g) => ({ value: g, label: t(`gradeName.${g}`) }))}
            />
            <Input
              aria-label={t('form.qty')}
              placeholder={t('form.qty')}
              value={row.qty}
              onChange={(e) => patch(i, { qty: e.target.value })}
            />
            <Button
              aria-label={t('form.remove')}
              disabled={rows.length === 1}
              onClick={() => setRows(rows.filter((_, n) => n !== i))}
            >
              {'✕'}
            </Button>
          </div>
        ))}
      </div>
      <div className="br-out-actions">
        <Button onClick={() => setRows([...rows, { item: '', grade: 'NEW', qty: '' }])}>
          {t('form.add')}
        </Button>
        <Button type="primary" loading={create.isPending} onClick={send}>
          {t('form.send')}
        </Button>
      </div>
    </Modal>
  );
}
