import type { User } from 'oidc-client-ts';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { ReactNode } from 'react';
import { setTokenProvider } from '@/api/client';
import { getUserManager } from './oidc';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error';

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  signIn: (returnTo?: string) => Promise<void>;
  signOut: () => Promise<void>;
  completeSignIn: () => Promise<string>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [user, setUser] = useState<User | null>(null);
  const userRef = useRef<User | null>(null);

  const apply = useCallback((next: User | null) => {
    userRef.current = next;
    setUser(next);
    setStatus(next && !next.expired ? 'authenticated' : 'unauthenticated');
  }, []);

  useEffect(() => {
    const manager = getUserManager();
    setTokenProvider(() => userRef.current?.access_token ?? null);
    const onLoaded = (u: User) => apply(u);
    const onUnloaded = () => apply(null);
    manager.events.addUserLoaded(onLoaded);
    manager.events.addUserUnloaded(onUnloaded);
    manager.events.addAccessTokenExpired(onUnloaded);
    manager.events.addSilentRenewError(onUnloaded);
    // Tokens are in memory only, so after a reload there is no user until the sign-in redirect completes.
    manager
      .getUser()
      .then(apply)
      .catch(() => setStatus('error'));
    return () => {
      manager.events.removeUserLoaded(onLoaded);
      manager.events.removeUserUnloaded(onUnloaded);
      manager.events.removeAccessTokenExpired(onUnloaded);
      manager.events.removeSilentRenewError(onUnloaded);
    };
  }, [apply]);

  const signIn = useCallback(async (returnTo = '/') => {
    await getUserManager().signinRedirect({ state: { returnTo } });
  }, []);

  const signOut = useCallback(async () => {
    const manager = getUserManager();
    const idToken = userRef.current?.id_token;
    apply(null);
    await manager.signoutRedirect(idToken ? { id_token_hint: idToken } : {});
  }, [apply]);

  const completeSignIn = useCallback(async () => {
    const signedIn = await getUserManager().signinCallback();
    apply(signedIn ?? null);
    const state = signedIn?.state as { returnTo?: string } | undefined;
    return state?.returnTo && state.returnTo.startsWith('/') ? state.returnTo : '/';
  }, [apply]);

  const value = useMemo(
    () => ({ status, user, signIn, signOut, completeSignIn }),
    [status, user, signIn, signOut, completeSignIn],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
