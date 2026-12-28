import { App as AntApp, Button, Drawer, Modal, Popconfirm, Select, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { OfficeNode, OfficeRole } from '@/api/brOrg';
import {
  useCreateRole,
  useDeactivateOffice,
  useOffice,
  useOfficeRoles,
  useRoleTemplatePosts,
} from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { formatNumber } from '@/features/br-common/format';
import { AssignUserModal } from './AssignUserModal';
import { GoLivePanel } from './GoLivePanel';
import { BR_ORG_NS } from './i18n';

export interface DrawerActions {
  /** `br.org.manage` */
  manageOffice: boolean;
  /** `br.roles.manage` */
  manageRoles: boolean;
  /** `br.hrm.manage` */
  manageUsers: boolean;
}

/** What each permission allows in the drawer. Kept pure so a test can check the rule. */
export function allowedActions(can: (code: string) => boolean): DrawerActions {
  return {
    manageOffice: can('br.org.manage'),
    manageRoles: can('br.roles.manage'),
    manageUsers: can('br.hrm.manage'),
  };
}

interface Props {
  officeKey: string | null;
  node: OfficeNode | null;
  actions: DrawerActions;
  onClose: () => void;
  onEdit: () => void;
  onChild: () => void;
}

const initial = (name: string) =>
  name
    .replace(/^(প্রকৌ\. |মোঃ |Engr\. |Md\. )/, '')
    .trim()
    .slice(0, 1);

function RoleCard({
  role,
  actions,
  onAssign,
}: {
  role: OfficeRole;
  actions: DrawerActions;
  onAssign: (role: OfficeRole) => void;
}) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const bn = i18n.language === 'bn';
  const lang = i18n.language;
  const scope =
    role.scope_mode === 'SELF' || role.reaches_stores <= 1
      ? t('drawer.thisOfficeOnly')
      : t('drawer.reaches', { n: formatNumber(role.reaches_stores, lang) });
  return (
    <div className="br-org-role" data-testid={`role-${role.code}`}>
      <div className="br-org-role-head">
        <span className="br-org-role-name">{role.code}</span>
        <Tag color={role.role_type === 'END_USER' ? 'green' : 'purple'}>
          {t(`roleType.${role.role_type}`, { defaultValue: role.role_type })}
        </Tag>
      </div>
      <div className="br-org-sub">
        {t('drawer.access')}: {scope}
      </div>
      {role.holders.length === 0 ? (
        <div className="br-org-vacant">
          <Tag color="gold">{t('drawer.vacant')}</Tag>
          {actions.manageUsers && (
            <Button size="small" type="primary" onClick={() => onAssign(role)}>
              {t('drawer.assign')}
            </Button>
          )}
        </div>
      ) : (
        role.holders.map((h) => (
          <div className="br-org-person" key={h.user_id}>
            <span className="br-org-avatar" aria-hidden="true">
              {initial(bn ? h.name_bn : h.name_en)}
            </span>
            <div>
              <div className="br-org-pn">
                {bn ? h.name_bn : h.name_en}{' '}
                {h.acting && <Tag color="orange">{t('drawer.acting')}</Tag>}
              </div>
              <div className="br-org-sub">
                {bn ? h.designation_bn : h.designation_en}
                {h.mobile ? ` · ${h.mobile}` : ''}
              </div>
            </div>
          </div>
        ))
      )}
    </div>
  );
}

/** The office drawer (docs/mockup/theme.html `officeDrawer`): information, roles with their holders, admin actions. */
export function OfficeDrawer({ officeKey, node, actions, onClose, onEdit, onChild }: Props) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const bn = i18n.language === 'bn';
  const office = useOffice(officeKey);
  const roles = useOfficeRoles(officeKey, actions.manageRoles);
  const deactivate = useDeactivateOffice();
  const createRole = useCreateRole();
  const [assigning, setAssigning] = useState<OfficeRole | null>(null);
  const [roleModal, setRoleModal] = useState(false);
  const [post, setPost] = useState('');
  const templatePosts = useRoleTemplatePosts(actions.manageRoles);

  const o = office.data;
  const name = (x: { name_bn: string; name_en: string }) => (bn ? x.name_bn : x.name_en);
  const childNames = node?.children.map(name).join(', ');

  const doDeactivate = async () => {
    if (!officeKey) return;
    try {
      await deactivate.mutateAsync(officeKey);
      void message.success(t('drawer.deactivated'));
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const doCreateRole = async () => {
    if (!officeKey || !post.trim()) return;
    try {
      await createRole.mutateAsync({ office: officeKey, template: post.trim().toUpperCase() });
      void message.success(t('role.created'));
      setRoleModal(false);
      setPost('');
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const showActions = actions.manageOffice;
  return (
    <>
      <Drawer
        open={officeKey !== null}
        onClose={onClose}
        size={460}
        mask={false}
        title={
          o ? (
            <div>
              <div className="br-org-kicker">{t('drawer.office')}</div>
              <div>{name(o)}</div>
              <div className="br-org-sub">
                {t('drawer.code')}: {o.key}
              </div>
            </div>
          ) : (
            officeKey
          )
        }
        footer={
          showActions && o ? (
            <div className="br-org-footer">
              <Button onClick={onChild}>{t('drawer.childOffice')}</Button>
              <Button onClick={onEdit}>{t('drawer.editOffice')}</Button>
              <Popconfirm
                title={t('drawer.deactivateAsk')}
                okText={t('drawer.deactivate')}
                cancelText={t('form.cancel')}
                onConfirm={() => void doDeactivate()}
              >
                <Button danger>{t('drawer.deactivate')}</Button>
              </Popconfirm>
            </div>
          ) : undefined
        }
      >
        {o && (
          <>
            <dl className="br-org-kv">
              <dt>{t('drawer.type')}</dt>
              <dd>{node ? (bn ? node.level_name_bn : node.level_name_en) : o.level}</dd>
              <dt>{t('drawer.parent')}</dt>
              <dd>{o.parent ?? t('drawer.none')}</dd>
              <dt>{t('drawer.status')}</dt>
              <dd>
                <Tag
                  color={
                    { LIVE: 'blue', PREPARING: 'gold', PROPOSED: 'orange', CLOSED: 'red' }[o.status]
                  }
                >
                  {t(`status.${o.status}`)}
                </Tag>
              </dd>
              {node && node.children.length > 0 && (
                <>
                  <dt>{t('drawer.children')}</dt>
                  <dd>{childNames}</dd>
                </>
              )}
              {o.station_code && (
                <>
                  <dt>{t('drawer.stations')}</dt>
                  <dd>{o.station_code}</dd>
                </>
              )}
              {o.address && (
                <>
                  <dt>{t('drawer.address')}</dt>
                  <dd>{o.address}</dd>
                </>
              )}
              {o.phone && (
                <>
                  <dt>{t('drawer.phone')}</dt>
                  <dd>{o.phone}</dd>
                </>
              )}
              {o.email && (
                <>
                  <dt>{t('drawer.email')}</dt>
                  <dd>{o.email}</dd>
                </>
              )}
            </dl>
            {showActions && o.has_store && o.status === 'PREPARING' && (
              <GoLivePanel officeKey={o.key} />
            )}
            <div className="br-org-sep" />
            <div className="br-org-roles-head">
              <h4>{t('drawer.rolesAndUsers')}</h4>
              {actions.manageRoles && (
                <Button size="small" onClick={() => setRoleModal(true)}>
                  {t('drawer.newRole')}
                </Button>
              )}
            </div>
            {!actions.manageRoles && <p className="br-org-sub">{t('drawer.noRolesAccess')}</p>}
            {(roles.data ?? []).map((r) => (
              <RoleCard key={r.code} role={r} actions={actions} onAssign={setAssigning} />
            ))}
            {actions.manageRoles && <p className="br-org-note">{t('drawer.roleNaming')}</p>}
          </>
        )}
      </Drawer>
      <AssignUserModal
        key={assigning?.code ?? 'none'}
        role={assigning}
        onClose={() => setAssigning(null)}
      />
      <Modal
        open={roleModal}
        title={t('role.template')}
        onCancel={() => setRoleModal(false)}
        onOk={() => void doCreateRole()}
        okButtonProps={{ disabled: !post.trim(), loading: createRole.isPending }}
        okText={t('form.save')}
        cancelText={t('form.cancel')}
      >
        <Select
          showSearch
          optionFilterProp="label"
          style={{ width: '100%' }}
          value={post || undefined}
          onChange={setPost}
          placeholder={t('role.choose')}
          options={(templatePosts.data ?? []).map((p) => ({
            value: p.post,
            label: `${p.post} · ${i18n.language === 'bn' ? p.name_bn : p.name_en}`,
          }))}
        />
      </Modal>
    </>
  );
}
