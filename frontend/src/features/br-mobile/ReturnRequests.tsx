import { App as AntApp } from 'antd';
import { useState } from 'react';
import { useAnswerReturn, useReturnRequests } from '@/api/brMobile';
import type { ReturnRequest } from '@/api/brMobile';
import { errorText } from '@/api/errors';
import { registerBrMobileStrings } from './i18n';
import { Choices, Pic } from './parts';
import { useWords } from './words';
import './br-mobile.css';

registerBrMobileStrings();

const GRADES = ['NEW', 'SH', 'US'] as const;

/** Unused items that requesters bring back: the store looks at them, picks the grade and takes them in. The same list
 *  stands on the phone home of the store and on the desktop Returns page. */
export function ReturnRequests() {
  const { t } = useWords();
  const list = useReturnRequests();
  const rows = list.data?.results ?? [];
  if (rows.length === 0) return null;
  return (
    <section className="br-m-returns" aria-label={t('back.title')}>
      <h2>{t('back.title')}</h2>
      <ul className="br-m-list">
        {rows.map((r) => (
          <Row key={r.id} r={r} />
        ))}
      </ul>
    </section>
  );
}

function Row({ r }: { r: ReturnRequest }) {
  const { t, pick, digits, qty } = useWords();
  const { message } = AntApp.useApp();
  const answer = useAnswerReturn();
  const [open, setOpen] = useState(false);
  const [grade, setGrade] = useState('');
  const [comment, setComment] = useState('');
  const send = async (body: { grade: string } | { comment: string }) => {
    try {
      await answer.mutateAsync({ id: r.id, ...body });
      void message.success(t('grade' in body ? 'back.taken' : 'back.refused'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const what = pick(r.item_name_bn, r.item_name_en);
  return (
    <li className="br-m-item wrap">
      <Pic icon="ret" tone="teal" />
      <div className="grow">
        <b>
          {what} · {qty(r.qty)} {r.uom}
        </b>
        <small>{[digits(r.number), r.reason].filter(Boolean).join(' · ')}</small>
      </div>
      <button
        type="button"
        className="br-m-btn out small"
        aria-expanded={open}
        aria-label={t('back.openItem', { what })}
        onClick={() => setOpen(!open)}
      >
        {t('back.open')}
      </button>
      {open && (
        <div className="br-m-inline">
          <Choices
            label={t('back.grade')}
            options={GRADES.map((g) => ({ value: g, label: t(`grade.${g}`) }))}
            value={[grade]}
            onChange={setGrade}
          />
          <button
            type="button"
            className="br-m-btn"
            disabled={!grade || answer.isPending}
            onClick={() => void send({ grade })}
          >
            {t('back.take')}
          </button>
          <input
            className="br-m-field"
            aria-label={t('back.why')}
            placeholder={t('back.why')}
            maxLength={300}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <button
            type="button"
            className="br-m-btn red"
            disabled={!comment.trim() || answer.isPending}
            onClick={() => void send({ comment })}
          >
            {t('back.refuse')}
          </button>
        </div>
      )}
    </li>
  );
}
