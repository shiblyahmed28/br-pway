import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { updatePreferences } from '@/api/accounts';
import { useMe } from '@/api/me';
import type { Me } from '@/api/me';
import { useActiveOrganizationId } from '@/api/organization';
import { setLanguage } from '@/i18n';
import { applyDensity } from '@/prefs/density';
import { PREF, readPref, writePref } from '@/prefs/storage';

/**
 * Keeps the language of this browser and of the server in step (renders nothing):
 *  - first sign-in of a user on this browser: a language chosen here before is sent to the server;
 *  - later: the server's value wins, so the language follows the user to another browser;
 *  - every change made here is saved to the server.
 */
export function PreferencesSync() {
  const me = useMe();
  const org = useActiveOrganizationId();
  const client = useQueryClient();
  const { i18n } = useTranslation(); // draws again when the language changes
  const applied = useRef<string | null>(null);
  const sent = useRef<string | null>(null);
  const save = useMutation({
    mutationFn: updatePreferences,
    meta: { silent: true },
    onSuccess: (prefs) =>
      client.setQueryData<Me>(['me', org], (old) => (old ? { ...old, preferences: prefs } : old)),
  });
  const send = (language: 'bn' | 'en') => {
    if (sent.current === language) return; // on its way already
    sent.current = language;
    save.mutate({ language }, { onSettled: () => (sent.current = null) });
  };
  const userId = me.data?.id;
  const server = me.data?.preferences;

  // 1. adopt (or send) once per user and browser session
  useEffect(() => {
    if (!userId || !server || applied.current === userId) return;
    applied.current = userId;
    const flag = `${PREF.synced}:${userId}`;
    const first = readPref(flag) === null;
    if (first) writePref(flag, '1');
    const local = readPref(PREF.language);
    const language = first && (local === 'bn' || local === 'en') ? local : server.language;
    if (language !== server.language) send(language);
    if (language !== i18n.language) setLanguage(language);
    applyDensity(server.density);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId, server]);

  // 2. save what the user changes here
  useEffect(() => {
    if (!server || applied.current !== userId) return;
    const language = i18n.language === 'bn' ? 'bn' : 'en';
    if (language !== server.language) send(language);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [i18n.language, server]);

  return null;
}
