import { Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useReceivableItems } from '@/api/brStockIn';
import { BR_STORE_NS } from '../i18n';

interface Props {
  office: string;
  label: string;
  value: string | undefined;
  onChange: (id: string) => void;
  /** Code of an item chosen beforehand, so that its name shows instead of its id. */
  code?: string;
}

/** An item box that searches the store's items by code or name. */
export function ItemSelect({ office, label, value, onChange, code = '' }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const [q, setQ] = useState(code);
  const found = useReceivableItems(office, q);
  const bn = i18n.language === 'bn';
  return (
    <Select
      aria-label={label}
      showSearch
      filterOption={false}
      value={value}
      placeholder={t('in.lines.search')}
      onSearch={setQ}
      onChange={onChange}
      options={found.data?.map((i) => ({
        value: i.id,
        label: `${i.code} · ${bn ? i.name_bn : i.name_en}`,
      }))}
    />
  );
}
