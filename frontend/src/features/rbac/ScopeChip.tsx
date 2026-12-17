import { Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import type { Assignment } from '@/api/accounts';
import { useOrgUnitTree } from '@/api/organizations';
import { flattenUnits } from '@/features/orgUnits';

/** Where an assignment applies: the whole organization, an organization unit (and below), or the role's default. */
export function ScopeChip({
  assignment,
}: {
  assignment: Pick<Assignment, 'scope_mode' | 'org_unit'>;
}) {
  const { t, i18n } = useTranslation('rbac');
  const tree = useOrgUnitTree(true);
  const unit = flattenUnits(tree.data).find((u) => u.id === assignment.org_unit);
  const label =
    assignment.scope_mode === 'ORG_UNIT'
      ? `${t('scope.ORG_UNIT')}: ${unit ? (i18n.language === 'bn' && unit.name_bn) || unit.name_en : '…'}`
      : t(`scope.${assignment.scope_mode}`);
  // FUTURE(4.3): warehouse chips (WAREHOUSES scope shows the warehouse codes).
  return <Tag className="chip">{label}</Tag>;
}
