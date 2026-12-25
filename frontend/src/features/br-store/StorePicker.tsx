import { Select } from 'antd';
import { useTranslation } from 'react-i18next';
import { useStores } from '@/api/brDirectOut';
import { BR_STORE_NS } from './i18n';

/** Names the store a page works for, for a person who has more than one; nothing for the keeper of one store. */
export function StorePicker({
  value,
  onChange,
}: {
  value: string | undefined;
  onChange: (key: string) => void;
}) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const stores = useStores();
  if ((stores.data?.length ?? 0) < 2) return null;
  return (
    <label className="br-out-field" style={{ maxWidth: 360 }}>
      <span>{t('out.store')}</span>
      <Select
        showSearch
        optionFilterProp="label"
        aria-label={t('out.store')}
        value={value}
        onChange={onChange}
        options={stores.data?.map((s) => ({
          value: s.key,
          label: i18n.language === 'bn' ? s.name_bn : s.name_en,
        }))}
      />
    </label>
  );
}
