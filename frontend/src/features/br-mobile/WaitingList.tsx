import { Link } from 'react-router';
import { useInbox } from '@/api/brStock';
import { Chip, ListState, Pic } from './parts';
import { useWords } from './words';

/** The papers that wait for the signed-in person, oldest rule of core's inbox first. */
export function WaitingList({ limit }: { limit?: number }) {
  const { t, pick, digits } = useWords();
  const inbox = useInbox('');
  const rows = inbox.data?.results ?? [];
  return (
    <>
      <ListState query={inbox} empty={rows.length === 0} text={t('approve.none')} />
      <ul className="br-m-list">
        {rows.slice(0, limit).map((r) => (
          <li key={r.id}>
            <Link to={`/m/approve/${r.id}`} className="br-m-item">
              <Pic icon="clock" tone="gold" />
              <span className="grow">
                <b>{pick(r.detail_bn, r.detail_en)}</b>
                <small>
                  {[
                    pick(r.type_name_bn, r.type_name_en),
                    digits(r.number),
                    pick(r.office_name_bn, r.office_name_en),
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </small>
              </span>
              <Chip tone="gold">{t('approve.open')}</Chip>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
