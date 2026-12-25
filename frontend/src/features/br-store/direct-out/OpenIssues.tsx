import { App as AntApp, Button, Popconfirm, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useAskOtp,
  useCancelOut,
  useConfirmOut,
  useOpenIssues,
  type Codes,
  type OtpAsk,
} from '@/api/brDirectOut';
import { errorText } from '@/api/errors';
import { formatDay } from '@/features/br-common/date';
import { formatQty } from '@/i18n/decimal';
import { BR_STORE_NS } from '../i18n';
import { OtpModal } from './OtpModal';

interface Props {
  office: string;
  onPosted: (doc: { id: string; challan: string }) => void;
}

/** The issues of the store that are not finished. One that was approved is handed over from here, with the code. */
export function OpenIssues({ office, onPosted }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const open = useOpenIssues(office);
  const askOtp = useAskOtp();
  const confirm = useConfirmOut();
  const cancel = useCancelOut();
  const [asked, setAsked] = useState<{ id: string; ask: OtpAsk } | null>(null);
  const [error, setError] = useState('');
  const bn = i18n.language === 'bn';
  const rows = open.data?.results ?? [];
  if (rows.length === 0) return null;
  const post = async (id: string, codes: Codes) => {
    const done = await confirm.mutateAsync({ id, codes });
    setAsked(null);
    onPosted({ id, challan: done.challan_no });
  };
  const start = async (id: string) => {
    setError('');
    try {
      const ask = await askOtp.mutateAsync(id);
      if (ask.otp_required) setAsked({ id, ask });
      else await post(id, {});
    } catch (e) {
      void message.error(errorText(e));
    }
  };
  return (
    <section className="br-out-card" aria-label={t('out.open.title')}>
      <h2>{t('out.open.title')}</h2>
      <table className="br-out-table">
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{formatDay(r.created_at, i18n.language)}</td>
              <td>
                {(bn ? r.receiver_name_bn : r.receiver_name_en || r.receiver_name_bn) ||
                  t('out.open.office')}
              </td>
              <td>
                {r.items.map((x) => (
                  <div key={x.code}>
                    {x.code} · {bn ? x.name_bn : x.name_en || x.name_bn} ·{' '}
                    {formatQty(String(x.qty), i18n.language, x.uom)} {x.uom}
                  </div>
                ))}
              </td>
              <td>
                <Tag color={r.stage === 'READY' ? 'green' : 'gold'}>{t(`out.open.${r.stage}`)}</Tag>
              </td>
              <td className="br-out-actions">
                {r.stage === 'READY' && (
                  <Button
                    size="small"
                    type="primary"
                    disabled={askOtp.isPending || confirm.isPending}
                    onClick={() => void start(r.id)}
                  >
                    {t('out.open.issue')}
                  </Button>
                )}
                <Popconfirm title={t('out.open.sure')} onConfirm={() => cancel.mutate(r.id)}>
                  <Button size="small" danger disabled={cancel.isPending}>
                    {t('out.open.cancel')}
                  </Button>
                </Popconfirm>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {asked && (
        <OtpModal
          ask={asked.ask}
          error={error}
          busy={confirm.isPending}
          onConfirm={(codes) => {
            setError('');
            post(asked.id, codes).catch((e: unknown) => setError(errorText(e)));
          }}
          onCancel={() => setAsked(null)}
        />
      )}
    </section>
  );
}
