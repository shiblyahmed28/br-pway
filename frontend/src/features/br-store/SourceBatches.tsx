import { DateField } from '@/components/ui/DateField';
import { App as AntApp, Button, Input, Modal, Select, Table, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useReceiveStores } from '@/api/brDirectOut';
import { useSaveSourceBatch, useSourceBatches, type SourceBatch } from '@/api/brStockIn';
import { errorText } from '@/api/errors';
import { formatDay } from '@/features/br-common/date';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from './i18n';

/** The projects, contracts and sections a store received from: correct a name or mark one finished. */
export function SourceBatches() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const stores = useReceiveStores();
  const [picked, setPicked] = useState<string>();
  const office = picked ?? stores.data?.[0]?.key;
  const list = useSourceBatches(office);
  const save = useSaveSourceBatch();
  const [edit, setEdit] = useState<SourceBatch>();
  const bn = i18n.language === 'bn';
  const run = async (body: Parameters<typeof save.mutateAsync>[0]) => {
    try {
      await save.mutateAsync(body);
      setEdit(undefined);
      void message.success(t('in.batch.saved'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <section className="br-out-card">
      <h2>{t('in.batch.title')}</h2>
      <p className="br-out-hint">{t('in.batch.hint')}</p>
      {(stores.data?.length ?? 0) > 1 && (
        <Select
          aria-label={t('in.batch.store')}
          style={{ minWidth: 240, marginBottom: 12 }}
          value={office}
          onChange={setPicked}
          options={stores.data?.map((s) => ({ value: s.key, label: bn ? s.name_bn : s.name_en }))}
        />
      )}
      <Table<SourceBatch>
        rowKey="id"
        size="small"
        loading={list.isLoading}
        pagination={false}
        locale={{ emptyText: t('in.batch.none') }}
        dataSource={list.data?.results ?? []}
        columns={[
          { title: t('in.batch.name'), dataIndex: 'title_bn' },
          {
            title: t('in.list.kind'),
            dataIndex: 'kind',
            render: (v: string) => t(`in.kind.${v}`),
          },
          { title: t('in.batch.ref'), dataIndex: 'reference_no' },
          {
            title: t('in.list.date'),
            dataIndex: 'date',
            render: (v: string | null) => formatDay(v, i18n.language),
          },
          {
            title: t('in.batch.receipts'),
            dataIndex: 'receipts',
            render: (v: number) => localizeDigits(v, i18n.language),
          },
          {
            title: '',
            render: (_: unknown, row: SourceBatch) => (
              <>
                {!row.is_active && <Tag>{t('in.batch.finished')}</Tag>}
                <Button type="link" onClick={() => setEdit(row)}>
                  {t('in.batch.edit')}
                </Button>
                <Button
                  type="link"
                  onClick={() => void run({ id: row.id, is_active: !row.is_active })}
                >
                  {t(row.is_active ? 'in.batch.finish' : 'in.batch.reopen')}
                </Button>
              </>
            ),
          },
        ]}
      />
      <Modal
        open={Boolean(edit)}
        title={t('in.batch.edit')}
        okText={t('in.batch.save')}
        cancelText={t('in.batch.cancel')}
        okButtonProps={{ disabled: !edit?.title_bn.trim(), loading: save.isPending }}
        onCancel={() => setEdit(undefined)}
        onOk={() =>
          edit &&
          void run({
            id: edit.id,
            title_bn: edit.title_bn,
            reference_no: edit.reference_no,
            date: edit.date || null,
          })
        }
      >
        {edit && (
          <div className="br-out-grid">
            <label className="br-out-field grow">
              <span>{t('in.batch.name')}</span>
              <Input
                aria-label={t('in.batch.name')}
                value={edit.title_bn}
                onChange={(e) => setEdit({ ...edit, title_bn: e.target.value })}
              />
            </label>
            <label className="br-out-field">
              <span>{t('in.batch.ref')}</span>
              <Input
                aria-label={t('in.batch.ref')}
                value={edit.reference_no}
                onChange={(e) => setEdit({ ...edit, reference_no: e.target.value })}
              />
            </label>
            <label className="br-out-field">
              <span>{t('in.list.date')}</span>
              <DateField
                allowClear
                aria-label={t('in.list.date')}
                value={edit.date ?? ''}
                onChange={(date) => setEdit({ ...edit, date })}
              />
            </label>
          </div>
        )}
      </Modal>
    </section>
  );
}
