import { App as AntApp, Button, Drawer, Form, Input, Select } from 'antd';
import { useEffect, useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import type { OfficeDetail, OfficeInput, OfficeNode, OfficeStatus } from '@/api/brOrg';
import { useCreateOffice, useUpdateOffice } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { BR_ORG_NS } from './i18n';
import { flattenOffices, levelsOf, officeLabel } from './officeTree';

export interface OfficeFormProps {
  open: boolean;
  tree: OfficeNode[];
  /** Edit this office; without it a new office is added. */
  office?: OfficeDetail | null;
  /** Pre-select this parent (the "Child office" action). */
  parentKey?: string | null;
  onClose: () => void;
  onSaved?: (key: string) => void;
}

interface Values {
  level: string;
  parent: string;
  display_code: string;
  name_bn: string;
  name_en: string;
  status: OfficeStatus;
  station_code: string;
  address: string;
  phone: string;
  email: string;
}

/** Add or edit an office (docs/mockup/theme.html `officeForm`). The server decides the key and the roles. */
export function OfficeForm({ open, tree, office, parentKey, onClose, onSaved }: OfficeFormProps) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const [form] = Form.useForm<Values>();
  const create = useCreateOffice();
  const update = useUpdateOffice();
  const editing = Boolean(office);
  const offices = useMemo(() => flattenOffices(tree), [tree]);
  const levels = useMemo(() => levelsOf(tree), [tree]);
  const bn = i18n.language === 'bn';
  const name = (o: { name_bn: string; name_en: string }) => (bn ? o.name_bn : o.name_en);

  const level = Form.useWatch('level', form);
  const parent = Form.useWatch('parent', form);
  const code = Form.useWatch('display_code', form);

  useEffect(() => {
    if (!open) return;
    form.resetFields();
    if (office) {
      form.setFieldsValue({
        level: office.level,
        parent: office.parent ?? undefined,
        display_code: office.display_code,
        name_bn: office.place_bn ?? office.name_bn,
        name_en: office.place_en ?? office.name_en,
        status: office.status,
        station_code: office.station_code ?? '',
        address: office.address,
        phone: office.phone,
        email: office.email,
      });
    } else {
      const p = offices.find((o) => o.key === parentKey);
      const below = p ? levels.find((l) => l.rank === p.level_rank + 1) : undefined;
      form.setFieldsValue({ parent: p?.key, level: below?.code });
    }
  }, [open, office, parentKey, offices, levels, form]);

  // A new office sits directly under the level above it, so the parent list follows the chosen level.
  const chosen = levels.find((l) => l.code === level);
  const parents = offices.filter((o) => !chosen || o.level_rank === chosen.rank - 1);
  const parentOffice = offices.find((o) => o.key === parent);
  const shown = chosen && code ? `${bn ? chosen.name_bn : chosen.name_en} ${code}` : '';

  // Live and closed have buttons of their own; an edit only moves between proposed and the first working state.
  const isStore = office ? office.has_store : offices.some((o) => o.level === level && o.has_store);
  const first: OfficeStatus = isStore ? 'PREPARING' : 'LIVE';
  const states: OfficeStatus[] =
    office && ['LIVE', 'CLOSED'].includes(office.status) ? [office.status] : ['PROPOSED', first];

  const submit = async () => {
    const v = await form.validateFields();
    try {
      if (office) {
        const body: Partial<OfficeInput> = {
          name_bn: v.name_bn,
          name_en: v.name_en,
          status: v.status,
          station_code: v.station_code || null,
          address: v.address ?? '',
          phone: v.phone ?? '',
          email: v.email ?? '',
        };
        if (v.parent && v.parent !== office.parent) body.parent = v.parent;
        await update.mutateAsync({ key: office.key, body });
        onSaved?.(office.key);
      } else {
        const made = await create.mutateAsync({
          level: v.level,
          parent: v.parent || null,
          display_code: v.display_code,
          name_bn: v.name_bn,
          name_en: v.name_en,
          status: v.status,
          station_code: v.station_code || null,
          address: v.address ?? '',
          phone: v.phone ?? '',
          email: v.email ?? '',
        });
        onSaved?.(made.key);
      }
      void message.success(t('form.saved'));
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const required = [{ required: true, message: t('form.required') }];
  return (
    <Drawer
      open={open}
      onClose={onClose}
      size={460}
      title={
        <div>
          <div>{editing ? t('form.titleEdit') : t('form.titleNew')}</div>
          <div className="br-org-sub">{t('form.adminOnly')}</div>
        </div>
      }
      footer={
        <div className="br-org-footer">
          <Button onClick={onClose}>{t('form.cancel')}</Button>
          <Button
            type="primary"
            loading={create.isPending || update.isPending}
            onClick={() => void submit()}
          >
            {t('form.save')}
          </Button>
        </div>
      }
    >
      <Form form={form} layout="vertical" requiredMark>
        <Form.Item name="level" label={t('form.level')} rules={required}>
          <Select
            disabled={editing}
            options={levels.map((l) => ({ value: l.code, label: bn ? l.name_bn : l.name_en }))}
          />
        </Form.Item>
        <div className="br-org-grid">
          <Form.Item name="name_bn" label={t('form.nameBn')} rules={required}>
            <Input />
          </Form.Item>
          <Form.Item name="name_en" label={t('form.nameEn')} rules={required}>
            <Input />
          </Form.Item>
          <Form.Item
            name="display_code"
            label={t('form.code')}
            rules={required}
            extra={
              shown ? t('form.codeHint', { shown, key: `${chosen?.code}-${code}` }) : undefined
            }
          >
            <Input disabled={editing} maxLength={12} />
          </Form.Item>
          <Form.Item name="status" label={t('form.status')}>
            <Select
              placeholder={t(`status.${first}`)}
              options={states.map((s) => ({ value: s, label: t(`status.${s}`) }))}
            />
          </Form.Item>
        </div>
        <Form.Item
          name="parent"
          label={t('form.parent')}
          rules={chosen && chosen.rank > 1 ? required : []}
        >
          <Select
            showSearch
            optionFilterProp="label"
            options={parents.map((o) => ({
              value: o.key,
              label: officeLabel(o, bn),
            }))}
          />
        </Form.Item>
        <Form.Item name="station_code" label={t('form.station')}>
          <Input />
        </Form.Item>
        <Form.Item name="address" label={t('form.address')}>
          <Input />
        </Form.Item>
        <div className="br-org-grid">
          <Form.Item name="phone" label={t('form.phone')}>
            <Input />
          </Form.Item>
          <Form.Item name="email" label={t('form.email')}>
            <Input />
          </Form.Item>
        </div>
        {!editing && (
          <div className="br-org-note">
            {t('form.autoRoles')}
            {parentOffice ? ` · ${name(parentOffice)}` : ''}
          </div>
        )}
      </Form>
    </Drawer>
  );
}
