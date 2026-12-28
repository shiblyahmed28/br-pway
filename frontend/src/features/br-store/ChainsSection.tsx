import { App as AntApp, Button, Segmented, Select, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import { useSaveApprover, useSaveChain } from '@/api/brStoreSettings';
import type { ChainRow } from '@/api/brStoreSettings';
import { errorText } from '@/api/errors';
import { useReason } from '@/components/useReason';
import { BR_STORE_NS } from './i18n';

const UP = '↑';
const CROSS = '✕';
const SEP = '›';

export const RESOLVERS = ['office_in_charge', 'sub_division', 'division', 'zone'] as const;

/** Approval chains by document (theme.html#settings, "Approval chains"): step chips with add, remove and reorder.
 *  The Store In-Charge step is shown but is put first or taken out by the In-Charge switch, not edited here. */
export function ChainsSection({
  chains,
  subdiv,
}: {
  chains: ChainRow[];
  subdiv: 'aen' | 'saen' | 'either';
}) {
  const { t } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const save = useSaveChain();
  const approver = useSaveApprover();
  const { ask, prompt } = useReason();
  const fail = (e: unknown) => void message.error(errorText(e));
  const write = (row: ChainRow, chain: string[]) =>
    ask(t(`settings.chain.doc.${row.doc_type}`), (reason) =>
      save.mutate({ doc_type: row.doc_type, chain, reason }, { onError: fail }),
    );

  return (
    <div className="br-set-card" id="s-wf">
      <h2>{t('settings.chain.title')}</h2>
      {chains.map((row) => {
        const free = RESOLVERS.filter((r) => !row.chain.includes(r));
        return (
          <div className="br-set-row" key={row.doc_type}>
            <div className="br-set-label">{t(`settings.chain.doc.${row.doc_type}`)}</div>
            <div className="br-chain">
              {row.chain.map((step, i) => (
                <span className="br-chain-step" key={step}>
                  {i > 0 ? <span aria-hidden="true">{SEP}</span> : null}
                  <Tag color="blue">{t(`settings.resolver.${step}`)}</Tag>
                  <Button
                    size="small"
                    type="text"
                    disabled={i === 0}
                    aria-label={`${t('settings.chain.up')} ${t(`settings.resolver.${step}`)}`}
                    onClick={() => {
                      const next = [...row.chain];
                      [next[i - 1], next[i]] = [next[i]!, next[i - 1]!];
                      write(row, next);
                    }}
                  >
                    {UP}
                  </Button>
                  <Button
                    size="small"
                    type="text"
                    aria-label={`${t('settings.remove')} ${t(`settings.resolver.${step}`)}`}
                    onClick={() =>
                      write(
                        row,
                        row.chain.filter((s) => s !== step),
                      )
                    }
                  >
                    {CROSS}
                  </Button>
                </span>
              ))}
              {free.length ? (
                <Select
                  size="small"
                  style={{ width: 190 }}
                  value={null}
                  placeholder={t('settings.chain.addStep')}
                  aria-label={`${t('settings.chain.addStep')} ${row.doc_type}`}
                  options={free.map((r) => ({ value: r, label: t(`settings.resolver.${r}`) }))}
                  onChange={(r: string) => write(row, [...row.chain, r])}
                />
              ) : null}
            </div>
            {row.doc_type === 'over_limit' ? (
              <div className="br-set-note">{t('settings.chain.overLimitNote')}</div>
            ) : null}
          </div>
        );
      })}
      <div className="br-set-row">
        <div className="br-set-label">{t('settings.chain.subdiv')}</div>
        <Segmented
          value={subdiv}
          aria-label={t('settings.chain.subdiv')}
          options={[
            { value: 'aen', label: t('settings.chain.aen') },
            { value: 'saen', label: t('settings.chain.saen') },
            { value: 'either', label: t('settings.chain.either') },
          ]}
          onChange={(v) =>
            ask(t('settings.chain.subdiv'), (reason) =>
              approver.mutate({ mode: String(v), reason }, { onError: fail }),
            )
          }
        />
      </div>
      <p className="br-set-note">{t('settings.chain.inchargeNote')}</p>
      {prompt}
    </div>
  );
}
