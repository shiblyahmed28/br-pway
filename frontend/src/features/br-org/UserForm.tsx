import { App as AntApp, Button, Drawer, Form, Input, Select, Upload } from 'antd';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { EmployeeInput, EmployeeRow, OfficeNode, PictureKind } from '@/api/brOrg';
import {
  fetchOfficeRoles,
  useAssignUser,
  useChangeRoles,
  useCreateEmployee,
  useDesignations,
  useGangs,
  useSetPicture,
  useUpdateEmployee,
} from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { BR_ORG_NS } from './i18n';
import { flattenOffices, officeLabel } from './officeTree';
import { useQuery } from '@tanstack/react-query';
import { PICTURE_TYPES } from './PicturesDrawer';

interface Values {
  name_bn: string;
  name_en: string;
  employee_no: string;
  designation: string;
  mobile: string;
  email: string;
  office: string;
  gang?: string;
  roles: string[];
}

type Pictures = Partial<Record<PictureKind, File>>;

/** New user: an employee record and, with a role chosen, a login (needs `br.hrm.manage`; photo and signature are
 * optional). With `person` the same form edits: details, a move to another office, and the roles there (D-BR-109). */
export function UserForm({
  open,
  person = null,
  tree,
  onClose,
}: {
  open: boolean;
  person?: EmployeeRow | null;
  tree: OfficeNode[];
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const [form] = Form.useForm<Values>();
  const bn = i18n.language === 'bn';
  const office = Form.useWatch('office', form);
  const designations = useDesignations();
  const create = useCreateEmployee();
  const update = useUpdateEmployee();
  const assign = useAssignUser();
  const changeRoles = useChangeRoles();
  const gangs = useGangs(open && office ? office : null);
  const setPicture = useSetPicture();
  const [pictures, setPictures] = useState<Pictures>({});
  const offices = useMemo(() => flattenOffices(tree), [tree]);
  const roles = useQuery({
    queryKey: ['br-org', 'roles', office],
    queryFn: () => fetchOfficeRoles(office),
    enabled: open && Boolean(office) && can('br.roles.manage'),
  });

  useEffect(() => {
    if (!open) return;
    form.resetFields();
    if (person)
      form.setFieldsValue({
        name_bn: person.name_bn,
        name_en: person.name_en,
        employee_no: person.employee_no ?? '',
        designation: person.designation,
        mobile: person.mobile ?? '',
        email: person.email ?? '',
        office: person.office,
        gang: person.gang ?? undefined,
        roles: person.roles.map((r) => r.code),
      });
  }, [open, form, person]);

  const close = () => {
    setPictures({});
    onClose();
  };

  const saveChanges = async (who: EmployeeRow, body: EmployeeInput, roles: string[]) => {
    await update.mutateAsync({ id: who.id, body });
    const before = who.roles.map((r) => r.code);
    const same = before.length === roles.length && roles.every((r) => before.includes(r));
    if (!same && who.user_id) await changeRoles.mutateAsync({ userId: who.user_id, roles });
    else if (!same) await assign.mutateAsync({ employee: who.id, roles });
    void message.success(t('userForm.saved'));
    close();
  };

  const submit = async () => {
    const v = await form.validateFields();
    const roles = v.roles ?? [];
    try {
      const body = {
        name_bn: v.name_bn,
        name_en: v.name_en || v.name_bn,
        employee_no: v.employee_no || null,
        designation: v.designation,
        office: v.office,
        mobile: v.mobile || null,
        email: v.email || null,
        gang: v.gang || null,
      };
      if (person) return await saveChanges(person, body, roles);
      const made = await create.mutateAsync(body);
      // The person exists now: a refused picture is told, and can be added again from the list.
      for (const [kind, file] of Object.entries(pictures) as [PictureKind, File | undefined][]) {
        if (!file) continue;
        try {
          await setPicture.mutateAsync({ id: made.id, kind, file });
        } catch (error) {
          void message.warning(`${t(`pictures.${kind}`)}: ${errorText(error)}`);
        }
      }
      if (roles.length && can('br.hrm.manage')) {
        const login = await assign.mutateAsync({ employee: made.id, roles });
        void message[login.link_sent ? 'success' : 'warning'](
          login.link_sent ? t('userForm.createdWithLink') : t('assign.linkFailed'),
        );
      } else {
        void message.success(t('userForm.created'));
      }
      close();
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const locked = Boolean(person?.user_id) && !person?.login_active;
  const required = [{ required: true, message: t('form.required') }];
  return (
    <Drawer
      open={open}
      onClose={close}
      destroyOnHidden
      size={460}
      title={
        <div>
          <div>{t(person ? 'userForm.editTitle' : 'userForm.title')}</div>
          <div className="br-org-sub">
            {t(person ? 'userForm.editSubtitle' : 'userForm.subtitle')}
          </div>
        </div>
      }
      footer={
        <div className="br-org-footer">
          <Button onClick={close}>{t('form.cancel')}</Button>
          <Button
            type="primary"
            loading={
              create.isPending ||
              update.isPending ||
              assign.isPending ||
              changeRoles.isPending ||
              setPicture.isPending
            }
            onClick={() => void submit()}
          >
            {t('form.save')}
          </Button>
        </div>
      }
    >
      <Form form={form} layout="vertical" requiredMark>
        <div className="br-org-grid">
          <Form.Item name="name_bn" label={t('form.nameBn')} rules={required}>
            <Input />
          </Form.Item>
          <Form.Item name="name_en" label={t('form.nameEn')}>
            <Input />
          </Form.Item>
          <Form.Item name="employee_no" label={t('userForm.employeeNo')}>
            <Input />
          </Form.Item>
          <Form.Item name="designation" label={t('userForm.designation')} rules={required}>
            <Select
              showSearch
              optionFilterProp="label"
              options={(designations.data?.results ?? []).map((d) => ({
                value: d.code,
                label: bn ? d.name_bn : d.name_en,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="mobile"
            label={t('userForm.mobile')}
            rules={[{ required: true, message: t('form.required') }]}
          >
            <Input inputMode="tel" />
          </Form.Item>
          <Form.Item name="email" label={t('form.email')}>
            <Input />
          </Form.Item>
        </div>
        <Form.Item name="office" label={t('userForm.office')} rules={required}>
          <Select
            showSearch
            optionFilterProp="label"
            onChange={() => form.setFieldsValue({ roles: [], gang: undefined })}
            options={offices.map((o) => ({
              value: o.key,
              label: officeLabel(o, bn),
            }))}
          />
        </Form.Item>
        {(gangs.data?.results.length ?? 0) > 0 && (
          <Form.Item name="gang" label={t('userForm.gang')}>
            <Select
              allowClear
              options={(gangs.data?.results ?? []).map((g) => ({
                value: g.number,
                label: localizeDigits(g.number, i18n.language),
              }))}
            />
          </Form.Item>
        )}
        {can('br.hrm.manage') && (
          <Form.Item
            name="roles"
            label={t('userForm.roles')}
            extra={t(
              locked
                ? 'userForm.rolesLocked'
                : person?.user_id
                  ? 'userForm.rolesEditHint'
                  : 'userForm.rolesHint',
            )}
            rules={person?.user_id && person.roles.length > 0 && !locked ? required : []}
          >
            <Select
              mode="multiple"
              disabled={!office || locked}
              loading={roles.isFetching}
              options={(roles.data ?? []).map((r) => ({
                value: r.code,
                label: `${r.code} — ${bn ? r.name_bn : r.name_en}`,
              }))}
            />
          </Form.Item>
        )}
        {!person && can('br.hrm.manage') && (
          <Form.Item label={t('pictures.title')} extra={t('pictures.hint')}>
            <div className="br-org-filters">
              {(['photo', 'signature'] as const).map((kind) => (
                <Upload
                  key={kind}
                  accept={PICTURE_TYPES}
                  maxCount={1}
                  beforeUpload={(file) => {
                    setPictures((now) => ({ ...now, [kind]: file }));
                    return false;
                  }}
                  onRemove={() => setPictures((now) => ({ ...now, [kind]: undefined }))}
                >
                  <Button>{t(`pictures.choose.${kind}`)}</Button>
                </Upload>
              ))}
            </div>
          </Form.Item>
        )}
      </Form>
    </Drawer>
  );
}
