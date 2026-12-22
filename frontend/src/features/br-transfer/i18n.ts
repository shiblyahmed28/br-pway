import i18n from '@/i18n';
import bn from '@/i18n/bn/br-transfer.json';
import en from '@/i18n/en/br-transfer.json';

export const BR_TRANSFER_NS = 'br-transfer';

/** Registers the transfer strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrTransferStrings(): void {
  i18n.addResourceBundle('bn', BR_TRANSFER_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_TRANSFER_NS, en, true, false);
}
