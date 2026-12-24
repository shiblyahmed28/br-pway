import {
  Alert,
  App as AntApp,
  Button,
  Checkbox,
  Drawer,
  Input,
  InputNumber,
  Select,
  Switch,
  Table,
} from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useCreateItem,
  useItemProfile,
  useOfficeSettings,
  useReorderLevels,
  useReclassifyItem,
  useRenameItem,
  useSaveOfficeSetting,
  useSaveProfile,
  useSaveReorder,
  useSimilarItems,
} from '@/api/brItems';
import type { MasterRow } from '@/api/brItems';
import { useOfficeTree } from '@/api/brOrg';
import type { OfficeNode } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { useDimensions } from '@/api/pools';
import { useCan } from '@/auth/useCan';
import { AttachmentList } from '@/components/AttachmentList';
import { PoolChip } from './PoolChip';
import { BR_ITEMS_NS, registerBrItemsStrings } from './i18n';
import { GAUGES, GROUPS, POOLS, UNITS } from './poolColors';

registerBrItemsStrings();

function stores(nodes: OfficeNode[]): OfficeNode[] {
  return nodes.flatMap((n) => [...(n.has_store ? [n] : []), ...stores(n.children)]);
}
const toNumber = (v: string | null | undefined) =>
  v === null || v === undefined ? null : Number(v);

/** The item drawer (docs/mockup/theme.html itemForm): names with the similar-name warning, BR attributes, allowed pools,
 *  sanction scale (default and per store), reorder levels (pool by default/store) and the item's papers. */
export function ItemDrawer({ item, onClose }: { item: MasterRow | null; onClose: () => void }) {
  const { t, i18n } = useTranslation(BR_ITEMS_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const mayEdit = can('br.items.manage');
  const creating = item === null;
  const id = item?.id ?? null;
  const fail = (error: unknown) => void message.error(errorText(error));

  const [nameBn, setNameBn] = useState(item?.name_bn ?? '');
  const [nameEn, setNameEn] = useState(item?.name_en ?? '');
  const [unit, setUnit] = useState<string>(item?.unit ?? 'NOS');
  const [group, setGroup] = useState<string>(item?.group ?? 'MISC');
  const [gauge, setGauge] = useState(item?.gauge ?? 'NA');
  const [section, setSection] = useState(item?.rail_section ?? '');
  const [pools, setPools] = useState<string[]>(item?.pools ?? []);
  const [sanction, setSanction] = useState<number | null>(toNumber(item?.sanction_scale_default));
  const [specBnEdit, setSpecBn] = useState<string | null>(null);
  const [specEnEdit, setSpecEn] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [extraReorder, setExtraReorder] = useState<string[]>([]);

  const profile = useItemProfile(id);
  const offices = useOfficeSettings(id);
  const reorder = useReorderLevels(id);
  const tree = useOfficeTree();
  const { pools: poolRows } = useDimensions();
  const similar = useSimilarItems(creating || nameBn !== item?.name_bn ? nameBn : '');
  const hits = (similar.data ?? []).filter((h) => h.id !== id);

  const create = useCreateItem();
  const rename = useRenameItem(id ?? '');
  const reclassify = useReclassifyItem(id ?? '');
  const saveProfile = useSaveProfile(id ?? '');
  const saveOffice = useSaveOfficeSetting(id ?? '');
  const saveReorder = useSaveReorder(id ?? '');

  const specBn = specBnEdit ?? profile.data?.spec_bn ?? '';
  const specEn = specEnEdit ?? profile.data?.spec_en ?? '';
  const poolId = (code: string) => poolRows.find((p) => p.code === code)?.id;
  const storeOffices = stores(tree.data ?? []);

  const save = async () => {
    try {
      if (creating) {
        await create.mutateAsync({
          name_bn: nameBn,
          name_en: nameEn,
          group_code: group,
          unit_code: unit,
          gauge,
          rail_section: section,
          pool_codes: pools,
          confirm_similar: confirmed,
        });
      } else {
        if (nameBn !== item.name_bn || nameEn !== item.name_en)
          await rename.mutateAsync({ name_bn: nameBn, name_en: nameEn });
        if (unit !== item.unit || group !== item.group)
          await reclassify.mutateAsync({
            ...(unit !== item.unit ? { unit_code: unit } : {}),
            ...(group !== item.group ? { group_code: group } : {}),
          });
        await saveProfile.mutateAsync({
          gauge,
          rail_section: section,
          sanction_scale_default: sanction === null ? null : String(sanction),
          spec_bn: specBn,
          spec_en: specEn,
          allowed_pool_ids: pools.map(poolId).filter((x): x is string => Boolean(x)),
        });
      }
      void message.success(t('master.saved'));
      onClose();
    } catch (error) {
      fail(error);
    }
  };

  const reorderOf = (pool: string, office: string | null) =>
    toNumber(reorder.data?.find((r) => r.pool === pool && r.office === office)?.level);
  const setReorder = (pool: string, office: string | null, level: number | null) =>
    saveReorder.mutate(
      { pool, office, level: level === null ? null : String(level) },
      { onError: fail },
    );

  const reorderOffices = Array.from(
    new Set([...(reorder.data ?? []).map((r) => r.office).filter(Boolean), ...extraReorder]),
  ) as string[];
  const officeRows = offices.data ?? [];
  const lang = i18n.language === 'bn' ? 'name_bn' : 'name_en';
  const addable = storeOffices.filter((o) => !officeRows.some((r) => r.office === o.key));

  return (
    <Drawer
      open
      width={640}
      onClose={onClose}
      title={creating ? t('master.drawer.new') : `${t('master.drawer.item')}: ${item.code}`}
      extra={
        mayEdit ? (
          <Button
            type="primary"
            onClick={() => void save()}
            loading={create.isPending || saveProfile.isPending || rename.isPending}
            disabled={!nameBn.trim() || (creating && pools.length === 0)}
          >
            {t('master.save')}
          </Button>
        ) : null
      }
    >
      <p className="br-muted-small">{t('master.drawer.audited')}</p>
      <div className="br-drawer-grid">
        <label>
          {t('master.field.nameBn')} *
          <Input
            value={nameBn}
            disabled={!mayEdit}
            aria-label={t('master.field.nameBn')}
            onChange={(e) => {
              setNameBn(e.target.value);
              setConfirmed(false);
            }}
          />
        </label>
        <label>
          {t('master.field.nameEn')}
          <Input
            value={nameEn}
            disabled={!mayEdit}
            aria-label={t('master.field.nameEn')}
            onChange={(e) => setNameEn(e.target.value)}
          />
        </label>
      </div>
      {hits.length > 0 ? (
        <Alert
          className="br-similar"
          type="warning"
          showIcon
          message={t('master.similar.title')}
          description={
            <div>
              {hits.map((h) => (
                <div key={h.id}>
                  {h.code} · {h.name_bn}{' '}
                  {h.match === 'old_spelling' ? <small>({t('master.similar.old')})</small> : null}
                </div>
              ))}
              {creating ? (
                <Checkbox checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)}>
                  {t('master.similar.confirm')}
                </Checkbox>
              ) : null}
            </div>
          }
        />
      ) : null}
      <div className="br-drawer-grid">
        <label>
          {t('master.field.code')}
          <Input value={item?.code ?? ''} disabled placeholder={t('master.field.codeAuto')} />
        </label>
        <label>
          {t('master.field.unit')}
          <Select
            style={{ width: '100%' }}
            disabled={!creating && !mayEdit}
            value={unit}
            aria-label={t('master.field.unit')}
            onChange={setUnit}
            options={UNITS.map((u) => ({ value: u, label: t(`cleanup.units.${u}`) }))}
          />
        </label>
        {creating || mayEdit ? (
          <label>
            {t('master.field.group')}
            <Select
              style={{ width: '100%' }}
              value={group}
              aria-label={t('master.field.group')}
              onChange={setGroup}
              options={GROUPS.map((g) => ({ value: g, label: t(`master.group.${g}`) }))}
            />
          </label>
        ) : null}
        <label>
          {t('master.field.gauge')}
          <Select
            style={{ width: '100%' }}
            disabled={!mayEdit}
            value={gauge}
            aria-label={t('master.field.gauge')}
            onChange={setGauge}
            options={GAUGES.map((g) => ({ value: g, label: g === 'NA' ? '—' : g }))}
          />
        </label>
        <label>
          {t('master.field.section')}
          <Input
            value={section}
            disabled={!mayEdit}
            aria-label={t('master.field.section')}
            onChange={(e) => setSection(e.target.value)}
          />
        </label>
      </div>
      <div className="br-drawer-section">{t('master.field.pools')}</div>
      <div className="br-drawer-pools">
        {POOLS.map((p) => (
          <label key={p}>
            <Checkbox
              disabled={!mayEdit}
              checked={pools.includes(p)}
              onChange={(e) =>
                setPools((cur) => (e.target.checked ? [...cur, p] : cur.filter((x) => x !== p)))
              }
              aria-label={t(`cleanup.pool.${p}`)}
            />{' '}
            <PoolChip code={p} />
          </label>
        ))}
      </div>
      {!creating ? (
        <>
          <div className="br-drawer-section">{t('master.field.sanction')}</div>
          <InputNumber
            style={{ width: 200 }}
            min={0}
            disabled={!mayEdit}
            value={sanction}
            aria-label={t('master.field.sanction')}
            onChange={setSanction}
          />
          <div className="br-muted-small">{t('master.field.sanctionHint')}</div>
          <Table
            size="small"
            rowKey="office"
            pagination={false}
            dataSource={officeRows}
            locale={{ emptyText: t('master.office.empty') }}
            columns={[
              {
                title: t('master.office.office'),
                dataIndex: 'office',
                render: (key: string) => {
                  const node = storeOffices.find((o) => o.key === key);
                  return node ? node[lang] : key;
                },
              },
              {
                title: t('master.field.sanction'),
                dataIndex: 'sanction_scale',
                render: (v: string | null, row) => (
                  <InputNumber
                    min={0}
                    disabled={!mayEdit}
                    defaultValue={toNumber(v) ?? undefined}
                    aria-label={`${t('master.field.sanction')} ${row.office}`}
                    onBlur={(e) => {
                      const text = e.target.value.trim();
                      saveOffice.mutate(
                        { office: row.office, sanction_scale: text === '' ? null : text },
                        { onError: fail },
                      );
                    }}
                  />
                ),
              },
              {
                title: t('master.office.enabled'),
                dataIndex: 'is_enabled',
                render: (v: boolean, row) => (
                  <Switch
                    disabled={!mayEdit}
                    checked={v}
                    aria-label={`${t('master.office.enabled')} ${row.office}`}
                    onChange={(on) =>
                      saveOffice.mutate({ office: row.office, is_enabled: on }, { onError: fail })
                    }
                  />
                ),
              },
            ]}
          />
          {mayEdit ? (
            <Select
              showSearch
              optionFilterProp="label"
              style={{ width: 280, marginTop: 8 }}
              placeholder={t('master.office.add')}
              aria-label={t('master.office.add')}
              value={null}
              onChange={(key: string) =>
                saveOffice.mutate({ office: key, is_enabled: true }, { onError: fail })
              }
              options={addable.map((o) => ({ value: o.key, label: o[lang] }))}
            />
          ) : null}
          <div className="br-drawer-section">{t('master.reorder.title')}</div>
          <Table
            size="small"
            rowKey="pool"
            pagination={false}
            dataSource={pools.map((p) => ({ pool: p }))}
            columns={[
              {
                title: t('master.reorder.pool'),
                dataIndex: 'pool',
                render: (p: string) => <PoolChip code={p} />,
              },
              {
                title: t('master.reorder.default'),
                dataIndex: 'pool',
                key: 'default',
                render: (p: string) => (
                  <InputNumber
                    key={`${p}-${reorderOf(p, null) ?? ''}`}
                    min={0}
                    disabled={!mayEdit}
                    defaultValue={reorderOf(p, null) ?? undefined}
                    aria-label={`${t('master.reorder.default')} ${p}`}
                    onBlur={(e) => {
                      const text = e.target.value.trim();
                      setReorder(p, null, text === '' ? null : Number(text));
                    }}
                  />
                ),
              },
              ...reorderOffices.map((o) => ({
                title: storeOffices.find((x) => x.key === o)?.[lang] ?? o,
                dataIndex: 'pool',
                key: o,
                render: (p: string) => (
                  <InputNumber
                    key={`${p}-${o}-${reorderOf(p, o) ?? ''}`}
                    min={0}
                    disabled={!mayEdit}
                    defaultValue={reorderOf(p, o) ?? undefined}
                    aria-label={`${t('master.reorder.office')} ${o} ${p}`}
                    onBlur={(e) => {
                      const text = e.target.value.trim();
                      setReorder(p, o, text === '' ? null : Number(text));
                    }}
                  />
                ),
              })),
            ]}
          />
          {mayEdit ? (
            <Select
              showSearch
              optionFilterProp="label"
              style={{ width: 280, marginTop: 8 }}
              placeholder={t('master.reorder.addStore')}
              aria-label={t('master.reorder.addStore')}
              value={null}
              onChange={(key: string) => setExtraReorder((cur) => [...cur, key])}
              options={storeOffices
                .filter((o) => !reorderOffices.includes(o.key))
                .map((o) => ({ value: o.key, label: o[lang] }))}
            />
          ) : null}
          <div className="br-drawer-section">{t('master.field.spec')}</div>
          <Input.TextArea
            rows={2}
            value={specBn}
            disabled={!mayEdit}
            aria-label={`${t('master.field.spec')} (bn)`}
            onChange={(e) => setSpecBn(e.target.value)}
          />
          <Input.TextArea
            rows={2}
            style={{ marginTop: 6 }}
            value={specEn}
            disabled={!mayEdit}
            aria-label={`${t('master.field.spec')} (en)`}
            onChange={(e) => setSpecEn(e.target.value)}
          />
          <div className="br-drawer-section">{t('master.field.papers')}</div>
          <AttachmentList ownerType="masterdata.item" ownerId={item.id} />
        </>
      ) : null}
    </Drawer>
  );
}
