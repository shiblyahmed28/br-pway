import { App as AntApp, Modal, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useQuery } from '@tanstack/react-query';
import type { EmployeeRow, OfficeRole } from '@/api/brOrg';
import { fetchEmployees, useAssignUser } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { BR_ORG_NS } from './i18n';

/** Gives a role to an employee of the office by making their login (needs `br.hrm.manage`). */
export function AssignUserModal({
  role,
  onClose,
}: {
  role: OfficeRole | null;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const assign = useAssignUser();
  const [search, setSearch] = useState('');
  const [picked, setPicked] = useState<string | undefined>();
  const bn = i18n.language === 'bn';

  const people = useQuery({
    queryKey: ['br-org', 'assign-candidates', role?.office, search],
    queryFn: () =>
      fetchEmployees({ office: role?.office ?? '', active: '1', q: search, page_size: '30' }),
    enabled: role !== null,
  });
  const options = (people.data?.results ?? [])
    .filter((e: EmployeeRow) => !e.has_login)
    .map((e) => ({
      value: e.id,
      label: `${bn ? e.name_bn : e.name_en} · ${e.designation}${e.mobile ? ` · ${e.mobile}` : ''}`,
      name: bn ? e.name_bn : e.name_en,
    }));

  const submit = async () => {
    if (!role || !picked) return;
    try {
      const made = await assign.mutateAsync({ employee: picked, roles: [role.code] });
      const name = options.find((o) => o.value === picked)?.name ?? '';
      void message[made.link_sent ? 'success' : 'warning'](
        made.link_sent ? t('assign.done', { name }) : t('assign.linkFailed'),
      );
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  return (
    <Modal
      open={role !== null}
      onCancel={onClose}
      onOk={() => void submit()}
      okText={t('assign.submit')}
      cancelText={t('form.cancel')}
      okButtonProps={{ disabled: !picked, loading: assign.isPending }}
      title={t('assign.title', { role: role?.code ?? '' })}
    >
      <p className="br-org-sub">{t('assign.hint')}</p>
      <Select
        showSearch
        style={{ width: '100%' }}
        placeholder={t('assign.search')}
        filterOption={false}
        onSearch={setSearch}
        value={picked}
        onChange={setPicked}
        options={options}
        loading={people.isFetching}
        aria-label={t('assign.employee')}
      />
    </Modal>
  );
}
