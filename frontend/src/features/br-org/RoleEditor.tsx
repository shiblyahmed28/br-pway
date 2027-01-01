import { App as AntApp, Button, Checkbox, Drawer, Select, Switch, Tag, Tree } from 'antd';
import type { DataNode } from 'antd/es/tree';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { OfficeNode, OfficeRole } from '@/api/brOrg';
import { useUpdateRole } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { usePermissionCatalogue } from '@/api/rbac';
import { BR_ORG_NS } from './i18n';
import { ACTIONS, buildMatrix, toggleCode } from './permMatrix';
import { checkedStores, defaultReach, diffScope } from './roleScope';

const DASHBOARDS = ['HQ', 'DEN', 'SUBDIV', 'INCHARGE', 'KEEPER', 'ADMIN', 'MOBILE'] as const;
const ROLE_TYPES = ['MONITORING', 'END_USER'] as const;

function toTreeData(nodes: OfficeNode[], bn: boolean): DataNode[] {
  return nodes.map((n) => ({
    key: n.key,
    title: `${bn ? n.name_bn : n.name_en} (${n.display_code})`,
    children: toTreeData(n.children, bn),
  }));
}

interface Props {
  role: OfficeRole | null;
  tree: OfficeNode[];
  onClose: () => void;
}

/** The role editor (docs/mockup/theme.html#users): dashboard, which stores it reaches, permission matrix, map flags. */
export function RoleEditor({ role, tree, onClose }: Props) {
  // Keyed by the role so its draft starts from the saved role each time it opens.
  return (
    <Drawer open={role !== null} onClose={onClose} size={560} destroyOnHidden title={role?.code}>
      {role && <Body key={role.code} role={role} tree={tree} onClose={onClose} />}
    </Drawer>
  );
}

function Body({
  role,
  tree,
  onClose,
}: {
  role: OfficeRole;
  tree: OfficeNode[];
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const bn = i18n.language === 'bn';
  const save = useUpdateRole();
  const catalogue = usePermissionCatalogue();
  const [dashboard, setDashboard] = useState(role.dashboard_type);
  const [roleType, setRoleType] = useState(role.role_type);
  const [mode, setMode] = useState(role.scope_mode);
  const [auto, setAuto] = useState(role.auto_include);
  const [mapView, setMapView] = useState(role.map_view);
  const [mapEdit, setMapEdit] = useState(role.map_edit);
  const [codes, setCodes] = useState(role.permissions);
  const defaults = useMemo(() => defaultReach(tree, role.office, mode), [tree, role.office, mode]);
  const [checked, setChecked] = useState(() =>
    checkedStores(
      defaultReach(tree, role.office, role.scope_mode),
      role.extra_offices,
      role.excluded_offices,
    ),
  );
  const treeData = useMemo(() => toTreeData(tree, bn), [tree, bn]);
  const stores = useMemo(() => {
    const out = new Set<string>();
    const walk = (list: OfficeNode[]) =>
      list.forEach((n) => {
        if (n.has_store) out.add(n.key);
        walk(n.children);
      });
    walk(tree);
    return out;
  }, [tree]);
  const matrix = useMemo(() => buildMatrix(catalogue.data ?? []), [catalogue.data]);
  const diff = diffScope(defaults, checked);

  const submit = async () => {
    try {
      await save.mutateAsync({
        office: role.office,
        code: role.code,
        body: {
          dashboard_type: dashboard,
          role_type: roleType,
          scope_mode: mode,
          auto_include: auto,
          map_view: mapView,
          map_edit: mapEdit,
          permissions: codes,
          ...diff,
        },
      });
      void message.success(t('roleEditor.saved'));
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const mark = (code: string, on: boolean) => setCodes((c) => toggleCode(c, code, on));
  return (
    <div className="br-org-roleeditor">
      <p className="br-org-sub">
        {t('roleEditor.office', { office: role.office })}{' '}
        <Tag color={roleType === 'END_USER' ? 'blue' : 'default'}>
          {t(`roleType.${roleType}`, { defaultValue: roleType })}
        </Tag>
      </p>
      <label className="br-org-label" htmlFor="role-dashboard">
        {t('roleEditor.dashboard')}
      </label>
      <Select
        id="role-dashboard"
        value={dashboard}
        onChange={setDashboard}
        style={{ width: '100%' }}
        options={DASHBOARDS.map((d) => ({ value: d, label: t(`dashboard.${d}`) }))}
      />
      <label className="br-org-label" htmlFor="role-type">
        {t('roleEditor.type')}
      </label>
      <Select
        id="role-type"
        value={roleType}
        onChange={setRoleType}
        style={{ width: '100%' }}
        options={ROLE_TYPES.map((r) => ({ value: r, label: t(`roleType.${r}`) }))}
      />
      <label className="br-org-label" htmlFor="role-mode">
        {t('roleEditor.scopeMode')}
      </label>
      <Select
        id="role-mode"
        value={mode}
        onChange={(v) => {
          setMode(v);
          setChecked(defaultReach(tree, role.office, v));
        }}
        style={{ width: '100%' }}
        options={[
          { value: 'SELF', label: t('roleEditor.self') },
          { value: 'SUBTREE', label: t('roleEditor.subtree') },
        ]}
      />
      <div className="br-org-label">{t('roleEditor.access')}</div>
      <div className="br-org-tree">
        <Tree
          checkable
          defaultExpandAll
          selectable={false}
          treeData={treeData}
          checkedKeys={checked}
          onCheck={(keys) => {
            const list = Array.isArray(keys) ? keys : keys.checked;
            setChecked(list.map(String).filter((k) => stores.has(k)));
          }}
        />
      </div>
      <p className="br-org-sub" data-testid="scope-diff">
        {t('roleEditor.diff', {
          extra: diff.extra_offices.length,
          excluded: diff.excluded_offices.length,
        })}
      </p>
      <Checkbox checked={auto} onChange={(e) => setAuto(e.target.checked)}>
        {t('roleEditor.autoInclude')}
      </Checkbox>

      <div className="br-org-label">{t('roleEditor.permissions')}</div>
      <table className="br-org-matrix">
        <thead>
          <tr>
            <th>{t('roleEditor.module')}</th>
            {ACTIONS.map((a) => (
              <th key={a}>{t(`roleEditor.${a}`)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((g) => [
            <tr key={g.module} className="br-org-matrix-module">
              <th colSpan={4}>{t(`permModule.${g.module}`, { defaultValue: g.module })}</th>
            </tr>,
            ...g.rows.map((r) => (
              <tr key={r.resource}>
                <td>
                  {Object.keys(r.cells).length > 0 && (bn ? r.label_bn : r.label_en)}
                  {r.other.map((d) => (
                    <Checkbox
                      key={d.code}
                      className="br-org-other"
                      checked={codes.includes(d.code)}
                      onChange={(e) => mark(d.code, e.target.checked)}
                    >
                      {bn ? d.name_bn : d.name_en}
                    </Checkbox>
                  ))}
                </td>
                {ACTIONS.map((a) => {
                  const d = r.cells[a];
                  return (
                    <td key={a}>
                      {d && (
                        <Checkbox
                          aria-label={d.code}
                          checked={codes.includes(d.code)}
                          onChange={(e) => mark(d.code, e.target.checked)}
                        />
                      )}
                    </td>
                  );
                })}
              </tr>
            )),
          ])}
        </tbody>
      </table>

      <div className="br-org-label">{t('roleEditor.map')}</div>
      <div className="br-org-switches">
        <label>
          <Switch checked={mapView} onChange={setMapView} /> {t('roleEditor.mapView')}
        </label>
        <label>
          <Switch checked={mapEdit} onChange={setMapEdit} /> {t('roleEditor.mapEdit')}
        </label>
      </div>
      <div className="br-org-footer">
        <Button onClick={onClose}>{t('form.cancel')}</Button>
        <Button type="primary" loading={save.isPending} onClick={() => void submit()}>
          {t('form.save')}
        </Button>
      </div>
    </div>
  );
}
