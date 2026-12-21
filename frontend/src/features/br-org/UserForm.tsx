import { App as AntApp, Button, Drawer, Form, Input, Select } from 'antd';
import { useEffect, useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import type { OfficeNode } from '@/api/brOrg';
import { fetchOfficeRoles, useAssignUser, useCreateEmployee, useDesignations } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { BR_ORG_NS } from './i18n';
import { flattenOffices } from './officeTree';
import { useQuery } from '@tanstack/react-query';

interface Values {
  name_bn: string;
  name_en: string;
  employee_no: string;
  designation: string;
  mobile: string;
  email: string;
  office: string;
  roles: string[];
}

/** New user: an employee record and, with a role chosen, a login (needs `br.hrm.manage`; photo and signature are TBD). */
export function UserForm({
  open,
  tree,
  onClose,
}: {
  open: boolean;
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
  const assign = useAssignUser();
  const offices = useMemo(() => flattenOffices(tree), [tree]);
  const roles = useQuery({
    queryKey: ['br-org', 'roles', office],
    queryFn: () => fetchOfficeRoles(office),
    enabled: open && Boolean(office) && can('br.roles.manage'),
  });

  useEffect(() => {
    if (open) form.resetFields();
  }, [open, form]);

  const submit = async () => {
    const v = await form.validateFields();
    try {
      const made = await create.mutateAsync({
        name_bn: v.name_bn,
        name_en: v.name_en || v.name_bn,
        employee_no: v.employee_no || null,
        designation: v.designation,
        office: v.office,
        mobile: v.mobile || null,
        email: v.email || null,
      });
      if (v.roles?.length && can('br.hrm.manage')) {
        const login = await assign.mutateAsync({ employee: made.id, roles: v.roles });
        void message[login.link_sent ? 'success' : 'warning'](
          login.link_sent ? t('userForm.createdWithLink') : t('assign.linkFailed'),
        );
      } else {
        void message.success(t('userForm.created'));
      }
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
          <div>{t('userForm.title')}</div>
          <div className="br-org-sub">{t('userForm.subtitle')}</div>
        </div>
      }
      footer={
        <div className="br-org-footer">
          <Button onClick={onClose}>{t('form.cancel')}</Button>
          <Button
            type="primary"
            loading={create.isPending || assign.isPending}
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
            onChange={() => form.setFieldValue('roles', [])}
            options={offices.map((o) => ({
              value: o.key,
              label: `${bn ? o.name_bn : o.name_en} (${o.display_code})`,
            }))}
          />
        </Form.Item>
        {can('br.hrm.manage') && (
          <Form.Item name="roles" label={t('userForm.roles')} extra={t('userForm.rolesHint')}>
            <Select
              mode="multiple"
              disabled={!office}
              loading={roles.isFetching}
              options={(roles.data ?? []).map((r) => ({
                value: r.code,
                label: `${r.code} — ${bn ? r.name_bn : r.name_en}`,
              }))}
            />
          </Form.Item>
        )}
        <p className="br-org-note">{t('userForm.photoTbd')}</p>
      </Form>
    </Drawer>
  );
}
