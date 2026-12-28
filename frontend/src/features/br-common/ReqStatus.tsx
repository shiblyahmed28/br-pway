import { useTranslation } from 'react-i18next';
import type { ReqStatus } from '@/api/brRequisitions';
import { formatDateTime } from '@/components/datetime';
import { BR_STORE_NS, registerBrStoreStrings } from '@/features/br-store/i18n';
import { localizeDigits } from '@/i18n/digits';

registerBrStoreStrings();

/** The words of one step of a requisition: what happened, and below it when, who, the challan and the reason. The
 *  server says which steps there are (`status_line`); the web page and the phone only show them. */
export function useStatusWords() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  return (step: ReqStatus) => ({
    title: t(`req.status.${step.key}.${step.result || step.state}`),
    small: [
      step.at ? formatDateTime(step.at, i18n.language) : '',
      i18n.language === 'bn' ? step.by_bn : step.by_en,
      step.challan_no ? localizeDigits(step.challan_no, i18n.language) : '',
      step.reason,
    ]
      .filter(Boolean)
      .join(' · '),
  });
}
