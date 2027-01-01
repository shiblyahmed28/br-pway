import { lazy, Suspense, useDeferredValue, useState } from 'react';
import { useMobileForm, useMobileItems } from '@/api/brMobile';
import type { MobileItem } from '@/api/brMobile';
import { MIcon } from './MIcon';
import { Choices, ListState, Pic } from './parts';
import { useWords } from './words';

const CameraScanner = lazy(() => import('@/components/scan/CameraScanner'));

/** Search, group chips and the items of the person's store. `action` draws what stands on the right of a row,
 *  `note` what stands under the name. */
export function ItemPicker({
  action,
  note,
}: {
  action: (item: MobileItem) => React.ReactNode;
  note?: (item: MobileItem) => React.ReactNode;
}) {
  const { t, pick, qtyUnit } = useWords();
  const [q, setQ] = useState('');
  const [group, setGroup] = useState('');
  const [page, setPage] = useState(1);
  const [camera, setCamera] = useState(false);
  const form = useMobileForm();
  const items = useMobileItems(useDeferredValue(q), group, page);
  const rows = items.data?.results ?? [];
  return (
    <>
      <div className="br-m-input">
        <MIcon name="search" size={18} />
        <input
          type="search"
          aria-label={t('searchItems')}
          placeholder={t('searchItems')}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
        />
        <button type="button" aria-label={t('scan')} onClick={() => setCamera(true)}>
          <MIcon name="scan" size={20} />
        </button>
      </div>
      <Choices
        label={t('groups')}
        options={[
          { value: '', label: t('all') },
          ...(form.data?.groups ?? []).map((g) => ({
            value: g.code,
            label: pick(g.name_bn, g.name_en),
          })),
        ]}
        value={[group]}
        onChange={(v) => {
          setGroup(v);
          setPage(1);
        }}
      />
      <ListState query={items} empty={rows.length === 0} text={t('noItems')} />
      <ul className="br-m-list">
        {rows.map((i) => (
          <li key={i.id} className="br-m-item">
            <Pic
              icon={i.level === 'IN' ? 'box' : 'alert'}
              tone={i.level === 'IN' ? 'blue' : i.level === 'LOW' ? 'gold' : 'grey'}
            />
            <div className="grow">
              <b>{pick(i.name_bn, i.name_en)}</b>
              <small>
                {i.code} · {i.qty === null ? t(`level.${i.level}`) : qtyUnit(i.qty, i.uom)}
              </small>
              {note?.(i)}
            </div>
            {action(i)}
          </li>
        ))}
      </ul>
      {(page > 1 || items.data?.more) && (
        <div className="br-m-pair">
          <button
            type="button"
            className="br-m-btn out"
            disabled={page === 1}
            onClick={() => setPage(page - 1)}
          >
            {t('previous')}
          </button>
          <button
            type="button"
            className="br-m-btn out"
            disabled={!items.data?.more}
            onClick={() => setPage(page + 1)}
          >
            {t('next')}
          </button>
        </div>
      )}
      {camera && (
        <Suspense fallback={null}>
          <CameraScanner
            onScan={(code) => {
              setQ(code.trim());
              setGroup('');
              setPage(1);
              setCamera(false);
            }}
            onClose={() => setCamera(false)}
          />
        </Suspense>
      )}
    </>
  );
}
