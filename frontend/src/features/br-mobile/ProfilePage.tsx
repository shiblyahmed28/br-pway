import { Link } from 'react-router';
import { endOtpSession } from '@/api/brComms';
import { useMe } from '@/api/me';
import { useMyScope } from '@/api/brScope';
import { useAuth } from '@/auth/AuthProvider';
import { setLanguage } from '@/i18n';
import { Choices, Head } from './parts';
import { homeOf } from './homeOf';
import { useWords } from './words';

/** Who is signed in, the language, where codes go, and the way out. */
export default function ProfilePage() {
  const { t, pick, lang } = useWords();
  const scope = useMyScope();
  const me = useMe();
  const { signOut } = useAuth();
  const s = scope.data;
  return (
    <>
      <Head title={t('nav.profile')} />
      <div className="br-m-body">
        <div className="br-m-card">
          <b>{pick(s?.person?.name_bn, s?.person?.name_en) || me.data?.display_name}</b>
          <small>
            {[
              pick(s?.title?.name_bn, s?.title?.name_en),
              s?.offices.length === 1
                ? `SSAE/WAY ${pick(s.offices[0]?.name_bn, s.offices[0]?.name_en)}`
                : '',
            ]
              .filter(Boolean)
              .join(' · ')}
          </small>
        </div>
        <h2>{t('language')}</h2>
        <Choices
          label={t('language')}
          options={[
            { value: 'bn', label: t('langBn') },
            { value: 'en', label: t('langEn') },
          ]}
          value={[lang]}
          onChange={(v) => setLanguage(v as 'bn' | 'en')}
        />
        <Link to="/br/otp-preference" className="br-m-btn out">
          {t('codeTo')}
        </Link>
        {homeOf(s) !== 'requester' && (
          <Link to="/br/dashboard" className="br-m-btn out">
            {t('fullSite')}
          </Link>
        )}
        <button
          type="button"
          className="br-m-btn red"
          onClick={() => void endOtpSession().then(() => signOut())}
        >
          {t('signOut')}
        </button>
      </div>
    </>
  );
}
