import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { markInboxAllRead, markInboxRead, useInbox } from '@/api/brComms';
import type { InboxItem } from '@/api/brComms';
import { formatDateTime } from '@/components/datetime';
import { Head, ListState, Pic } from './parts';
import { phoneLink, useWords } from './words';

/** The messages to the person, newest first; a tap reads one and opens what it is about. */
export default function AlertsPage() {
  const { t, lang } = useWords();
  const navigate = useNavigate();
  const client = useQueryClient();
  const inbox = useInbox(true);
  // shown as read at once; the server's answer is read afterwards and puts right what failed
  const mark = (which: (id: string) => boolean) => {
    const now = new Date().toISOString();
    client.setQueryData<{ count: number; results: InboxItem[] }>(['br-comms', 'inbox'], (old) =>
      old
        ? {
            ...old,
            results: old.results.map((r) =>
              which(r.id) ? { ...r, read_at: r.read_at ?? now } : r,
            ),
          }
        : old,
    );
  };
  const onSettled = () => client.invalidateQueries({ queryKey: ['br-comms'] });
  const read = useMutation({
    mutationFn: markInboxRead,
    onMutate: (id) => mark((x) => x === id),
    onSettled,
  });
  const readAll = useMutation({
    mutationFn: markInboxAllRead,
    onMutate: () => mark(() => true),
    onSettled,
  });
  const rows = inbox.data?.results ?? [];
  const open = (item: InboxItem) => {
    if (!item.read_at) read.mutate(item.id);
    const to = phoneLink(item.link);
    if (to) void navigate(to);
  };
  return (
    <>
      <Head title={t('nav.alerts')} />
      <div className="br-m-body">
        <ListState query={inbox} empty={rows.length === 0} text={t('noAlerts')} />
        {rows.some((r) => !r.read_at) && (
          <button
            type="button"
            className="br-m-btn out small"
            disabled={readAll.isPending}
            onClick={() => readAll.mutate()}
          >
            {t('readAll')}
          </button>
        )}
        <ul className="br-m-list">
          {rows.map((r) => (
            <li key={r.id}>
              <button
                type="button"
                className={`br-m-item${r.read_at ? '' : ' unread'}`}
                onClick={() => open(r)}
              >
                <Pic icon="bell" tone={r.read_at ? 'grey' : 'green'} />
                <span className="grow">
                  <b>{r.subject || r.event_code}</b>
                  <small>{r.body}</small>
                  <small>{formatDateTime(r.created_at, lang)}</small>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
