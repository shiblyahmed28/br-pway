import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useCan } from '@/auth/useCan';
import { BR_HELP_NS, registerBrHelpStrings } from './i18n';
import '../br-reports/br-reports.css';

registerBrHelpStrings();

/** One guide per kind of work; the steps are `topic.<key>.steps` in the strings. */
export const HELP_TOPICS: { key: string; permission: string | null; route: string }[] = [
  { key: 'directOut', permission: 'br.store.issue', route: '/br/out' },
  { key: 'stockIn', permission: 'br.store.receive', route: '/br/in' },
  { key: 'requisition', permission: 'workflow.requisition.create', route: '/br/requisitions' },
  { key: 'transferAsk', permission: 'br.transfer.dispatch', route: '/br/transfer' },
  { key: 'transferOrder', permission: 'br.transfer.order', route: '/br/transfer' },
  { key: 'purchase', permission: 'br.pr.view', route: '/br/pr' },
  { key: 'audit', permission: 'br.audit.run', route: '/br/audit' },
  { key: 'monthly', permission: 'br.reports.view', route: '/br/monthly' },
  { key: 'approvals', permission: null, route: '/br/approvals' },
  { key: 'code', permission: null, route: '/br/otp-preference' },
];

/** The user guide (docs/mockup/theme.html `help`): short steps, only for the work this person may do. */
export default function HelpPage() {
  const { t } = useTranslation(BR_HELP_NS);
  const can = useCan();
  const mine = HELP_TOPICS.filter((x) => x.permission === null || can(x.permission));
  return (
    <div className="br-page br-out">
      <h1>{t('title')}</h1>
      <p>{t('subtitle')}</p>
      <div className="br-cards">
        {mine.map((x) => (
          <article key={x.key} className="br-card" aria-label={t(`topic.${x.key}.title`)}>
            <h3>{t(`topic.${x.key}.title`)}</h3>
            <ol>
              {(t(`topic.${x.key}.steps`, { returnObjects: true }) as string[]).map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ol>
            <Link to={x.route}>{t('open')}</Link>
          </article>
        ))}
      </div>
    </div>
  );
}
