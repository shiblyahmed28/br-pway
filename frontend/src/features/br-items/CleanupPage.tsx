import { unitName } from '@/components/ui/Qty';
import { App as AntApp, Button, Input, Popconfirm, Select, Switch, Table, Tag, Upload } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  downloadCleanupMapping,
  useApproveCleanup,
  useCleanupBatch,
  useCleanupBatches,
  useUpdateCleanupGroup,
  useUploadCleanup,
  useItemMaster,
} from '@/api/brItems';
import type { CleanupDecision, CleanupGroup, CleanupGroupPatch } from '@/api/brItems';
import { errorText } from '@/api/errors';
import { LoadingState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { BR_ITEMS_NS, registerBrItemsStrings } from './i18n';
import './br-items.css';

registerBrItemsStrings();

const GROUP_CODES = ['RAIL', 'SLPR', 'FISH', 'PNC', 'FAST', 'MISC'] as const;
const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'] as const;
const UNITS = ['NOS', 'SET', 'DOZEN', 'LITRE', 'POUND', 'GALLON', 'CUFT', 'FT'] as const;
const REPORT_TILES = [
  'raw_rows',
  'groups',
  'new_items',
  'merged',
  'skipped',
  'flagged_rows',
] as const;

/** The review of an item clean-up batch (docs/mockup/theme.html table pattern): groups with their raw spellings, an
 *  editable name, pools, unit and a decision, then Approve to create the items. */
export default function CleanupPage() {
  const { t, i18n } = useTranslation(BR_ITEMS_NS);
  const { message } = AntApp.useApp();
  const batches = useCleanupBatches();
  const [picked, setPicked] = useState<string | undefined>();
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [q, setQ] = useState('');
  const current = picked ?? batches.data?.[0]?.id;
  const detail = useCleanupBatch(current, flaggedOnly, q);
  const upload = useUploadCleanup();
  const update = useUpdateCleanupGroup(current ?? '');
  const approve = useApproveCleanup();
  const batch = detail.data;
  const draft = batch?.status === 'DRAFT';
  const num = (n: number) => localizeDigits(n, i18n.language);
  const fail = (error: unknown) => void message.error(errorText(error));

  const save = (group: CleanupGroup, patch: CleanupGroupPatch) =>
    update.mutate({ id: group.id, patch }, { onError: fail });

  const columns: ColumnsType<CleanupGroup> = [
    {
      title: t('cleanup.col.name'),
      dataIndex: 'name_bn',
      width: 320,
      render: (value: string, group) => (
        <>
          {draft ? (
            <Input
              key={`${group.id}-${value}`}
              defaultValue={value}
              aria-label={`${t('cleanup.col.name')} ${group.key}`}
              onBlur={(e) => {
                const next = e.target.value.trim();
                if (next && next !== value) save(group, { name_bn: next });
              }}
            />
          ) : (
            <span>{value}</span>
          )}
          {group.similar?.length ? (
            <small>{t('cleanup.similar', { names: group.similar.join('; ') })}</small>
          ) : null}
        </>
      ),
    },
    {
      title: t('cleanup.col.group'),
      dataIndex: 'group_code',
      width: 170,
      render: (value: string, group) => (
        <Select
          size="small"
          style={{ width: '100%' }}
          disabled={!draft}
          value={value}
          aria-label={`${t('cleanup.col.group')} ${group.key}`}
          options={GROUP_CODES.map((g) => ({ value: g, label: t(`master.group.${g}`) }))}
          onChange={(next: string) => save(group, { group_code: next })}
        />
      ),
    },
    {
      title: t('cleanup.col.pools'),
      dataIndex: 'pool_codes',
      width: 220,
      render: (codes: string[], group) => (
        <Select
          mode="multiple"
          size="small"
          style={{ width: '100%' }}
          disabled={!draft}
          value={codes}
          aria-label={`${t('cleanup.col.pools')} ${group.key}`}
          options={POOLS.map((p) => ({ value: p, label: t(`cleanup.pool.${p}`) }))}
          onChange={(next: string[]) => save(group, { pool_codes: next })}
        />
      ),
    },
    {
      title: t('cleanup.col.unit'),
      dataIndex: 'unit_code',
      width: 150,
      render: (unit: string, group) => (
        <Select
          size="small"
          style={{ width: '100%' }}
          disabled={!draft}
          value={unit}
          aria-label={`${t('cleanup.col.unit')} ${group.key}`}
          options={UNITS.map((u) => ({ value: u, label: unitName(u, i18n.language) }))}
          onChange={(next: string) => save(group, { unit_code: next })}
        />
      ),
    },
    {
      title: t('cleanup.col.decision'),
      dataIndex: 'decision',
      width: 190,
      render: (decision: CleanupDecision, group) => (
        <div className="br-cleanup-decision">
          <Select
            size="small"
            style={{ width: '100%' }}
            disabled={!draft}
            value={decision}
            aria-label={`${t('cleanup.col.decision')} ${group.key}`}
            options={(['NEW', 'MERGE', 'SKIP'] as const).map((d) => ({
              value: d,
              label: t(`cleanup.decision.${d}`),
              // a merge needs its target: only the suggested one (the name exists) can be chosen here
              disabled: d === 'MERGE' && group.merge_item === null,
            }))}
            onChange={(next: CleanupDecision) => save(group, { decision: next })}
          />
          {group.merge_item_code ? (
            <small>{t('cleanup.mergeInto', { code: group.merge_item_code })}</small>
          ) : null}
          {draft && (
            <MergeTarget
              group={group}
              onPick={(id) => save(group, { merge_item: id, decision: 'MERGE' })}
            />
          )}
        </div>
      ),
    },
    {
      title: t('cleanup.col.flag'),
      dataIndex: 'flag_reasons',
      render: (reasons: string[]) => (
        <>
          {reasons.map((r) => (
            <Tag key={r} color="gold">
              {t(`cleanup.flag.${r}`)}
            </Tag>
          ))}
        </>
      ),
    },
  ];

  if (batches.isLoading) return <LoadingState />;
  return (
    <div className="br-page br-cleanup">
      <h1>{t('cleanup.title')}</h1>
      <p>{t('cleanup.subtitle')}</p>
      <div className="br-cleanup-bar">
        <Upload
          accept=".tsv,.txt"
          showUploadList={false}
          beforeUpload={(file) => {
            upload.mutate(file, {
              onSuccess: (made) => {
                setPicked(made.id);
                void message.success(t('cleanup.uploaded'));
              },
              onError: fail,
            });
            return false;
          }}
        >
          <Button loading={upload.isPending}>{t('cleanup.upload')}</Button>
        </Upload>
        {(batches.data?.length ?? 0) > 1 ? (
          <Select
            style={{ minWidth: 260 }}
            value={current}
            aria-label={t('cleanup.batch')}
            onChange={setPicked}
            options={(batches.data ?? []).map((b) => ({
              value: b.id,
              label: `${b.source_name} · ${t(`cleanup.status.${b.status}`)}`,
            }))}
          />
        ) : null}
      </div>
      {!current ? (
        <p className="br-cleanup-empty">{t('cleanup.noBatch')}</p>
      ) : !batch ? (
        <LoadingState />
      ) : (
        <>
          <div className="br-cleanup-tiles">
            {REPORT_TILES.map((key) => (
              <div key={key} className="br-cleanup-tile">
                <strong>{num(batch.report[key] ?? 0)}</strong>
                <span>{t(`cleanup.report.${key}`)}</span>
              </div>
            ))}
            {batch.status === 'APPROVED' ? (
              <>
                <div className="br-cleanup-tile">
                  <strong>{num(batch.report.items_created ?? 0)}</strong>
                  <span>{t('cleanup.report.items_created')}</span>
                </div>
                <div className="br-cleanup-tile">
                  <strong>{num(batch.report.pools_set ?? 0)}</strong>
                  <span>{t('cleanup.report.pools_set')}</span>
                </div>
              </>
            ) : null}
          </div>
          <div className="br-cleanup-bar">
            <Input.Search
              allowClear
              style={{ maxWidth: 280 }}
              placeholder={t('cleanup.search')}
              aria-label={t('cleanup.search')}
              onSearch={setQ}
            />
            <label className="br-cleanup-switch">
              <Switch
                checked={flaggedOnly}
                onChange={setFlaggedOnly}
                aria-label={t('cleanup.flaggedOnly')}
              />{' '}
              {t('cleanup.flaggedOnly')}
            </label>
            <Tag color={draft ? 'blue' : 'blue'}>{t(`cleanup.status.${batch.status}`)}</Tag>
            <span className="br-cleanup-spacer" />
            <Button onClick={() => void downloadCleanupMapping(batch.id)}>
              {t('cleanup.export')}
            </Button>
            {draft ? (
              <Popconfirm
                title={t('cleanup.approveAsk')}
                onConfirm={() =>
                  approve.mutate(batch.id, {
                    onSuccess: () => void message.success(t('cleanup.approved')),
                    onError: fail,
                  })
                }
              >
                <Button type="primary" loading={approve.isPending}>
                  {t('cleanup.approve')}
                </Button>
              </Popconfirm>
            ) : null}
          </div>
          <Table<CleanupGroup>
            size="small"
            rowKey="id"
            columns={columns}
            dataSource={batch.groups}
            loading={detail.isFetching}
            scroll={{ x: 'max-content' }}
            pagination={{ pageSize: 25, showSizeChanger: false }}
            locale={{ emptyText: t('cleanup.empty') }}
            expandable={{
              expandedRowRender: (group) => (
                <ul className="br-cleanup-variants">
                  {group.variants.map((v) => (
                    <li key={v.line}>
                      <span>{v.raw_name}</span>{' '}
                      <small>
                        {v.pool} · {v.grade} ·{' '}
                        {t('cleanup.lines', { n: localizeDigits(v.line, i18n.language) })}
                      </small>
                    </li>
                  ))}
                </ul>
              ),
            }}
          />
        </>
      )}
    </div>
  );
}

/** Pick any item to merge this group into (D-BR-074): a search box over the item master, not only the suggestion. */
function MergeTarget({ group, onPick }: { group: CleanupGroup; onPick: (id: string) => void }) {
  const { t, i18n } = useTranslation(BR_ITEMS_NS);
  const [q, setQ] = useState('');
  const found = useItemMaster({ q, pool: '', gauge: '', page: 1 });
  const bn = i18n.language === 'bn';
  return (
    <Select
      size="small"
      showSearch
      filterOption={false}
      style={{ width: '100%' }}
      value={undefined}
      placeholder={t('cleanup.mergePick')}
      aria-label={`${t('cleanup.mergePick')} ${group.key}`}
      onSearch={setQ}
      onChange={onPick}
      options={found.data?.results.map((i) => ({
        value: i.id,
        label: `${i.code} · ${bn ? i.name_bn : i.name_en}`,
      }))}
    />
  );
}
