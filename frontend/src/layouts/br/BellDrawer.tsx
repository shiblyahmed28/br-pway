import { Button, Drawer } from 'antd';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { markInboxAllRead, markInboxRead, useBellCount, useInbox } from '@/api/brComms';
import type { InboxItem } from '@/api/brComms';
import { useUnreadCount } from '@/api/notifications';
import { EmptyState, ErrorState, LoadingState } from '@/components/states';
import { formatDateTime } from '@/components/datetime';
import { registerBrCommsStrings, BR_COMMS_NS } from '@/features/br-comms/i18n';
import { localizeDigits } from '@/i18n/digits';
import { Icon } from '@/layouts/icons';

registerBrCommsStrings();

/**
 * The header bell of the BR shell: BR notifications (br_comms inbox) with core's own count added, so nothing core
 * says is lost. The drawer lists the BR messages; "Other notifications" opens core's page.
 */
export function BellDrawer() {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const navigate = useNavigate();
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const bell = useBellCount();
  const core = useUnreadCount();
  const inbox = useInbox(open, i18n.language);
  const unread = (bell.data?.unread ?? 0) + (core.data?.count ?? 0);

  const refresh = () => {
    void client.invalidateQueries({ queryKey: ['br-comms', 'bell'] });
    void client.invalidateQueries({ queryKey: ['br-comms', 'inbox'] });
  };
  const read = useMutation({ mutationFn: markInboxRead, onSuccess: refresh });
  const readAll = useMutation({ mutationFn: markInboxAllRead, onSuccess: refresh });

  const openOne = (item: InboxItem) => {
    if (!item.read_at) read.mutate(item.id);
    setOpen(false);
    // only paths inside this app
    if (item.link.startsWith('/') && !item.link.startsWith('//')) void navigate(item.link);
  };

  let body;
  if (inbox.isLoading) body = <LoadingState />;
  else if (inbox.isError || !inbox.data)
    body = <ErrorState title={t('notify.bell.failed')} onRetry={() => void inbox.refetch()} />;
  else if (inbox.data.results.length === 0)
    body = <EmptyState title={t('notify.bell.empty')} text={t('notify.bell.emptyText')} />;
  else
    body = (
      <ul className="notification-list">
        {inbox.data.results.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              className={item.read_at ? 'notification' : 'notification unread'}
              onClick={() => openOne(item)}
            >
              <span className="notification-title">{item.subject || item.event_code}</span>
              <span className="notification-body">{item.body}</span>
              <span className="muted">{formatDateTime(item.created_at, i18n.language)}</span>
            </button>
          </li>
        ))}
      </ul>
    );

  return (
    <>
      <button
        type="button"
        className="icon-btn"
        aria-label={t('notify.bell.label')}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <Icon name="bell" />
        {unread > 0 && (
          <span className="dot" data-testid="unread-count">
            {localizeDigits(unread > 99 ? '99+' : unread, i18n.language)}
          </span>
        )}
      </button>
      <Drawer
        open={open}
        onClose={() => setOpen(false)}
        title={t('notify.bell.title')}
        extra={
          (bell.data?.unread ?? 0) > 0 && (
            <Button size="small" loading={readAll.isPending} onClick={() => readAll.mutate()}>
              {t('notify.bell.markAll')}
            </Button>
          )
        }
        styles={{ wrapper: { maxWidth: '100vw' } }}
      >
        {body}
        <p className="drawer-footer">
          <Link to="/notifications" onClick={() => setOpen(false)}>
            {t('notify.bell.others')}
          </Link>
        </p>
      </Drawer>
    </>
  );
}
