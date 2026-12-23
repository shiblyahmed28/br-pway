import { formatKm, parseKm } from './kmNotation';
import {
  App as AntApp,
  Alert,
  Button,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Table,
  Tag,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { Gang, Section } from '@/api/brOrg';
import { useGangs, useOfficeTree, useSaveGang, useSaveSection, useSections } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { LoadingState } from '@/components/states';
import { BR_ORG_NS, registerBrOrgStrings } from './i18n';
import { flattenOffices } from './officeTree';
import './br-org.css';

registerBrOrgStrings();

type Editing = { kind: 'section'; row: Section | null } | { kind: 'gang'; row: Gang | null } | null;

/** Sections and gangs of a store (an SSAE/WAY sees only their own; a wider role picks the store). */
export function GangsPage() {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const bn = i18n.language === 'bn';
  const tree = useOfficeTree();
  const stores = useMemo(
    () => flattenOffices(tree.data ?? []).filter((o) => o.has_store),
    [tree.data],
  );
  const [picked, setPicked] = useState<string | null>(null);
  const office = picked ?? stores[0]?.key ?? null;
  const sections = useSections(office);
  const gangs = useGangs(office);
  const saveSection = useSaveSection();
  const saveGang = useSaveGang();
  const [editing, setEditing] = useState<Editing>(null);
  const [form] = Form.useForm<Record<string, unknown>>();
  const name = (o: { name_bn: string; name_en: string }) => (bn ? o.name_bn : o.name_en);

  if (tree.isLoading) return <LoadingState />;

  const open = (next: Editing) => {
    setEditing(next);
    form.resetFields();
    if (next?.row)
      form.setFieldsValue({
        ...next.row,
        km_from: formatKm(next.row.km_from),
        km_to: formatKm(next.row.km_to),
      });
  };

  const submit = async () => {
    if (!editing || !office) return;
    const v = await form.validateFields();
    for (const k of ['km_from', 'km_to']) if (k in v) v[k] = parseKm(v[k]);
    try {
      if (editing.kind === 'section') {
        await saveSection.mutateAsync({
          id: editing.row?.id,
          body: editing.row ? v : { ...v, office },
        });
      } else {
        await saveGang.mutateAsync({ id: editing.row?.id, body: v as Partial<Gang> });
      }
      void message.success(t('gangs.saved'));
      setEditing(null);
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const sectionColumns: ColumnsType<Section> = [
    { title: t('gangs.section'), render: (_, s) => name(s) },
    { title: t('gangs.kmFrom'), dataIndex: 'km_from', render: (v: string) => formatKm(v) },
    { title: t('gangs.kmTo'), dataIndex: 'km_to', render: (v: string) => formatKm(v) },
    {
      title: '',
      render: (_, s) => (
        <Button size="small" onClick={() => open({ kind: 'section', row: s })}>
          {t('roleEditor.edit')}
        </Button>
      ),
    },
  ];
  const gangColumns: ColumnsType<Gang> = [
    { title: t('gangs.number'), dataIndex: 'number' },
    { title: t('gangs.section'), render: (_, g) => (bn ? g.section_name_bn : g.section_name_en) },
    {
      title: `${t('gangs.kmFrom')} – ${t('gangs.kmTo')}`,
      render: (_, g) => `${formatKm(g.km_from)} – ${formatKm(g.km_to)}`,
    },
    {
      title: t('gangs.people'),
      render: (_, g) => `${g.mate_count} / ${g.keyman_count} / ${g.wayman_count}`,
    },
    {
      title: t('users.status'),
      render: (_, g) => (
        <Tag color={g.is_active ? 'green' : 'default'}>
          {g.is_active ? t('users.active') : t('status.INACTIVE')}
        </Tag>
      ),
    },
    {
      title: '',
      render: (_, g) => (
        <Button size="small" onClick={() => open({ kind: 'gang', row: g })}>
          {t('roleEditor.edit')}
        </Button>
      ),
    },
  ];

  return (
    <div className="br-org">
      <div className="br-org-crumb">{t('gangs.breadcrumb')}</div>
      <div className="br-org-top">
        <div>
          <h1>{t('gangs.title')}</h1>
          <p className="br-org-sub">{t('gangs.subtitle')}</p>
        </div>
        {stores.length > 1 && (
          <Select
            showSearch
            optionFilterProp="label"
            value={office ?? undefined}
            onChange={setPicked}
            style={{ minWidth: 280 }}
            aria-label={t('users.office')}
            options={stores.map((o) => ({ value: o.key, label: `${name(o)} (${o.display_code})` }))}
          />
        )}
      </div>
      {!office ? (
        <Alert type="info" showIcon message={t('empty')} />
      ) : (
        <>
          <div className="br-org-roles-head">
            <h4>{t('gangs.sections')}</h4>
            <Button size="small" onClick={() => open({ kind: 'section', row: null })}>
              + {t('gangs.newSection')}
            </Button>
          </div>
          <Table
            rowKey="id"
            size="middle"
            columns={sectionColumns}
            dataSource={sections.data?.results ?? []}
            pagination={false}
            loading={sections.isLoading}
          />
          <div className="br-org-roles-head" style={{ marginTop: 20 }}>
            <h4>{t('gangs.gangs')}</h4>
            <Button size="small" onClick={() => open({ kind: 'gang', row: null })}>
              + {t('gangs.newGang')}
            </Button>
          </div>
          <Table
            rowKey="id"
            size="middle"
            columns={gangColumns}
            dataSource={gangs.data?.results ?? []}
            pagination={false}
            loading={gangs.isLoading}
          />
        </>
      )}
      <Modal
        open={editing !== null}
        onCancel={() => setEditing(null)}
        onOk={() => void submit()}
        okText={t('form.save')}
        cancelText={t('form.cancel')}
        confirmLoading={saveSection.isPending || saveGang.isPending}
        title={editing?.kind === 'section' ? t('gangs.section') : t('gangs.gang')}
        destroyOnHidden
      >
        <Form form={form} layout="vertical">
          {editing?.kind === 'section' ? (
            <>
              <Form.Item
                name="name_bn"
                label={t('form.nameBn')}
                rules={[{ required: true, message: t('form.required') }]}
              >
                <Input />
              </Form.Item>
              <Form.Item
                name="name_en"
                label={t('form.nameEn')}
                rules={[{ required: true, message: t('form.required') }]}
              >
                <Input />
              </Form.Item>
              <Form.Item name="km_from" label={t('gangs.kmFrom')}>
                <Input inputMode="decimal" />
              </Form.Item>
              <Form.Item name="km_to" label={t('gangs.kmTo')}>
                <Input inputMode="decimal" />
              </Form.Item>
            </>
          ) : (
            <>
              <Form.Item
                name="number"
                label={t('gangs.number')}
                rules={[{ required: true, message: t('form.required') }]}
              >
                <Input disabled={Boolean(editing?.row)} maxLength={8} />
              </Form.Item>
              <Form.Item
                name="section"
                label={t('gangs.section')}
                rules={[{ required: true, message: t('form.required') }]}
              >
                <Select
                  options={(sections.data?.results ?? []).map((s) => ({
                    value: s.id,
                    label: name(s),
                  }))}
                />
              </Form.Item>
              <Form.Item name="km_from" label={t('gangs.kmFrom')}>
                <Input inputMode="decimal" />
              </Form.Item>
              <Form.Item name="km_to" label={t('gangs.kmTo')}>
                <Input inputMode="decimal" />
              </Form.Item>
              <Form.Item name="mate_count" label={t('gangs.mate')}>
                <InputNumber min={0} />
              </Form.Item>
              <Form.Item name="keyman_count" label={t('gangs.keyman')}>
                <InputNumber min={0} />
              </Form.Item>
              <Form.Item name="wayman_count" label={t('gangs.wayman')}>
                <InputNumber min={0} />
              </Form.Item>
            </>
          )}
        </Form>
      </Modal>
    </div>
  );
}

export default GangsPage;
