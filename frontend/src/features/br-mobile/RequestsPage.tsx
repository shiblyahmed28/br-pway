import { useState } from 'react';
import { Link } from 'react-router';
import { useMyRequests } from '@/api/brMobile';
import type { MobileReq, MobileTab } from '@/api/brMobile';
import { Chip, Choices, Head, ListState, Pic } from './parts';
import { statusOf, useWords } from './words';
import type { ChipTone } from './words';
import type { MIconName } from './MIcon';

const ICON: Record<ChipTone, MIconName> = {
  gold: 'clock',
  blue: 'swap',
  red: 'alert',
  grey: 'check',
};

export function RequestRow({ r }: { r: MobileReq }) {
  const { t, pick, digits } = useWords();
  const s = statusOf(r);
  return (
    <li>
      <Link to={`/m/requests/${r.id}`} className="br-m-item">
        <Pic icon={s.key === 'ready' ? 'box' : ICON[s.tone]} tone={s.tone} />
        <span className="grow">
          <b>{pick(r.items_bn.join(', '), r.items_en.join(', '))}</b>
          <small>{digits(r.number)}</small>
        </span>
        <Chip tone={s.tone}>{t(`status.${s.key}`)}</Chip>
      </Link>
    </li>
  );
}

/** Screen 6: the person's own requests, how each stands by colour. */
export default function RequestsPage() {
  const { t, digits } = useWords();
  const [tab, setTab] = useState<MobileTab>('active');
  const list = useMyRequests(tab);
  const rows = list.data?.results ?? [];
  const n = (key: string) => digits(list.data?.counts[key] ?? 0);
  return (
    <>
      <Head title={t('tile.mine')} />
      <div className="br-m-body">
        <Choices
          label={t('tile.mine')}
          options={(['active', 'finished', 'closed'] as const).map((k) => ({
            value: k,
            label: `${t(`tab.${k}`)} ${n(k)}`,
          }))}
          value={[tab]}
          onChange={(v) => setTab(v as MobileTab)}
        />
        <ListState query={list} empty={rows.length === 0} text={t('noRequests')} />
        <ul className="br-m-list">
          {rows.map((r) => (
            <RequestRow key={r.id} r={r} />
          ))}
        </ul>
        <Link to="/m/new" className="br-m-btn">
          + {t('tile.new')}
        </Link>
      </div>
    </>
  );
}
