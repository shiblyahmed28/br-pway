import { useSearchParams } from 'react-router';
import {
  App as AntApp,
  Alert,
  Button,
  Input,
  Popconfirm,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { EmployeeRow, OfficeRole } from '@/api/brOrg';
import {
  useActivateLogin,
  useDeactivateLogin,
  useEmployees,
  ALL_OFFICES,
  useOfficeRoles,
  useOfficeTree,
  useResetLogin,
} from '@/api/brOrg';
import { unlockOtp } from '@/api/brComms';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { LoadingState } from '@/components/states';
import { BR_ORG_NS, registerBrOrgStrings } from './i18n';
import { flattenOffices, officeLabel } from './officeTree';
import { PicturesDrawer } from './PicturesDrawer';
import { RoleEditor } from './RoleEditor';
import { UserForm } from './UserForm';
import './br-org.css';

registerBrOrgStrings();

const ALL = 'all';

/** Users and roles (docs/mockup/theme.html#users): the mini HRM list, the user form and the role editor. */
export function UsersPage() {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const tree = useOfficeTree();
  const bn = i18n.language === 'bn';
  const [params] = useSearchParams();
  const [search, setSearch] = useState(params.get('q') ?? ''); // the map's person link opens the list filtered
  const [office, setOffice] = useState(ALL);
  const [roleType, setRoleType] = useState(ALL);
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);
  const [roleOffice, setRoleOffice] = useState<string | null>(null);
  const [editing, setEditing] = useState<OfficeRole | null>(null);
  const [picturesOf, setPicturesOf] = useState<string | null>(null);
  const reset = useResetLogin();
  const deactivate = useDeactivateLogin();
  const activate = useActivateLogin();
  const [person, setPerson] = useState<EmployeeRow | null>(null);
  const manageUsers = can('br.hrm.manage');
  const manageRoles = can('br.roles.manage');

  const query: Record<string, string> = { page: String(page), page_size: '20' };
  if (search) query.q = search;
  if (office !== ALL) query.office = office;
  if (roleType !== ALL) query.role_type = roleType;
  const employees = useEmployees(query);
  const offices = useMemo(() => flattenOffices(tree.data ?? []), [tree.data]);
  const roles = useOfficeRoles(roleOffice, manageRoles);

  if (tree.isLoading) return <LoadingState />;
  const name = (o: { name_bn: string; name_en: string }) => (bn ? o.name_bn : o.name_en);
  const officeOptions = offices.map((o) => ({
    value: o.key,
    label: officeLabel(o, bn),
  }));

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      void message.success(ok);
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const columns: ColumnsType<EmployeeRow> = [
    { title: t('users.name'), render: (_, e) => name(e) },
    {
      title: t('users.designation'),
      render: (_, e) => (bn ? e.designation_name_bn : e.designation_name_en),
    },
    { title: t('users.mobile'), dataIndex: 'mobile' },
    {
      title: t('users.role'),
      render: (_, e) =>
        e.roles.length === 0
          ? '—'
          : e.roles.map((r) => (
              <Tag key={r.code} color={r.role_type === 'END_USER' ? 'green' : 'purple'}>
                {r.code}
              </Tag>
            )),
    },
    {
      title: t('users.status'),
      render: (_, e) =>
        !e.has_login ? (
          <Tag>{t('users.noLogin')}</Tag>
        ) : e.login_active ? (
          <Tag color="green">{t('users.active')}</Tag>
        ) : (
          <Tag color="red">{t('users.locked')}</Tag>
        ),
    },
  ];
  if (manageUsers) {
    columns.push({
      title: '',
      render: (_, e) => (
        <Space wrap>
          <Button size="small" onClick={() => setPerson(e)}>
            {t('users.edit')}
          </Button>
          <Button size="small" onClick={() => setPicturesOf(e.id)}>
            {t('pictures.button')}
          </Button>
          {e.user_id && !e.login_active && (
            <Button
              size="small"
              onClick={() =>
                void act(
                  async () => activate.mutateAsync(e.user_id as string),
                  t('users.activated'),
                )
              }
            >
              {t('users.activate')}
            </Button>
          )}
          {e.user_id && e.login_active && (
            <>
              <Button
                size="small"
                onClick={() =>
                  void act(async () => reset.mutateAsync(e.user_id as string), t('users.linkSent'))
                }
              >
                {t('users.resetLink')}
              </Button>
              <Button
                size="small"
                onClick={() => void act(async () => unlockOtp(e.id), t('users.otpUnlocked'))}
              >
                {t('users.otpUnlock')}
              </Button>
              <Popconfirm
                title={t('users.deactivateAsk')}
                onConfirm={() =>
                  void act(
                    async () => deactivate.mutateAsync(e.user_id as string),
                    t('users.deactivated'),
                  )
                }
              >
                <Button size="small" danger>
                  {t('users.deactivate')}
                </Button>
              </Popconfirm>
            </>
          )}
        </Space>
      ),
    });
  }

  const roleColumns: ColumnsType<OfficeRole> = [
    { title: t('users.role'), dataIndex: 'code' },
    ...(roleOffice === ALL_OFFICES ? [{ title: t('users.office'), dataIndex: 'office' }] : []),
    {
      title: t('drawer.type'),
      render: (_, r) => t(`roleType.${r.role_type}`, { defaultValue: r.role_type }),
    },
    {
      title: t('roleEditor.dashboard'),
      render: (_, r) => t(`dashboard.${r.dashboard_type}`, { defaultValue: r.dashboard_type }),
    },
    {
      title: t('roleEditor.access'),
      render: (_, r) => t('drawer.reaches', { n: r.reaches_stores }),
    },
    {
      title: '',
      render: (_, r) => (
        <Button size="small" onClick={() => setEditing(r)}>
          {t('roleEditor.edit')}
        </Button>
      ),
    },
  ];

  return (
    <div className="br-org">
      <div className="br-org-crumb">{t('users.breadcrumb')}</div>
      <div className="br-org-top">
        <div>
          <h1>{t('users.title')}</h1>
          <p className="br-org-sub">{t('users.subtitle')}</p>
        </div>
        <Button type="primary" onClick={() => setFormOpen(true)}>
          + {t('users.newUser')}
        </Button>
      </div>
      <Tabs
        items={[
          {
            key: 'users',
            label: `${t('users.tabUsers')} (${employees.data?.count ?? 0})`,
            children: (
              <>
                <div className="br-org-filters">
                  <Input.Search
                    allowClear
                    placeholder={t('users.search')}
                    onSearch={(v) => {
                      setSearch(v);
                      setPage(1);
                    }}
                    style={{ maxWidth: 280 }}
                  />
                  <Select
                    showSearch
                    optionFilterProp="label"
                    value={office}
                    onChange={(v) => {
                      setOffice(v);
                      setPage(1);
                    }}
                    style={{ minWidth: 240 }}
                    options={[{ value: ALL, label: t('zone.all') }, ...officeOptions]}
                    aria-label={t('users.office')}
                  />
                  <Select
                    value={roleType}
                    onChange={(v) => {
                      setRoleType(v);
                      setPage(1);
                    }}
                    style={{ minWidth: 200 }}
                    aria-label={t('users.roleType')}
                    options={[
                      { value: ALL, label: t('zone.all') },
                      { value: 'MONITORING', label: t('roleType.MONITORING') },
                      { value: 'END_USER', label: t('roleType.END_USER') },
                    ]}
                  />
                </div>
                {employees.isError ? (
                  <Alert type="error" showIcon message={errorText(employees.error)} />
                ) : (
                  <Table
                    rowKey="id"
                    size="middle"
                    loading={employees.isLoading}
                    columns={columns}
                    dataSource={employees.data?.results ?? []}
                    pagination={{
                      current: page,
                      pageSize: 20,
                      total: employees.data?.count ?? 0,
                      showSizeChanger: false,
                      onChange: setPage,
                    }}
                  />
                )}
              </>
            ),
          },
          ...(manageRoles
            ? [
                {
                  key: 'roles',
                  label: t('users.tabRoles'),
                  children: (
                    <>
                      <div className="br-org-filters">
                        <Select
                          showSearch
                          optionFilterProp="label"
                          placeholder={t('users.pickOffice')}
                          value={roleOffice ?? undefined}
                          onChange={setRoleOffice}
                          style={{ minWidth: 320 }}
                          options={[
                            { value: ALL_OFFICES, label: t('users.allOffices') },
                            ...officeOptions,
                          ]}
                          aria-label={t('users.office')}
                        />
                      </div>
                      <Table
                        rowKey="code"
                        size="middle"
                        loading={roles.isLoading}
                        columns={roleColumns}
                        dataSource={roles.data ?? []}
                        pagination={false}
                      />
                    </>
                  ),
                },
              ]
            : []),
        ]}
      />
      <UserForm
        open={formOpen || person !== null}
        person={person}
        tree={tree.data ?? []}
        onClose={() => {
          setFormOpen(false);
          setPerson(null);
        }}
      />
      <PicturesDrawer
        employee={employees.data?.results.find((e) => e.id === picturesOf) ?? null}
        onClose={() => setPicturesOf(null)}
      />
      <RoleEditor role={editing} tree={tree.data ?? []} onClose={() => setEditing(null)} />
    </div>
  );
}

export default UsersPage;
