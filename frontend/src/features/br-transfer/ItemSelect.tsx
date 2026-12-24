import { Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useTransferItems } from '@/api/brTransfer';
import { BR_TRANSFER_NS } from './i18n';

interface Props {
  label: string;
  value: string | undefined;
  onChange: (id: string) => void;
}

/** Searches bulk items by code or name (a picker any transfer role may use). */
export function ItemSelect({ label, value, onChange }: Props) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const [q, setQ] = useState('');
  const found = useTransferItems(q, value);
  const bn = i18n.language === 'bn';
  return (
    <Select
      aria-label={label}
      showSearch
      filterOption={false}
      value={value}
      placeholder={t('finder.pick')}
      onSearch={setQ}
      onChange={onChange}
      options={found.data?.results.map((i) => ({
        value: i.id,
        label: `${i.code} · ${bn ? i.name_bn : i.name_en}`,
      }))}
    />
  );
}

export const GRADES = ['NEW', 'SH', 'US'];
