import { useQueryClient } from '@tanstack/react-query';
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
import { setUnauthorizedHandler } from '@/api/client';
import { ApiError } from '@/api/errors';
import { logout } from '@/api/login';
import { fetchMe } from '@/api/me';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error';

interface AuthContextValue {
  status: AuthStatus;
  /** True after the server ended a session that was open here; the login page says so. */
  ended: boolean;
  /** Ask the server who is signed in: at the start, after a login, and for "try again". */
  check: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/** The session is a cookie no script can read, so the server is asked who is signed in (`/api/v1/me/`). */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [ended, setEnded] = useState(false);
  const queryClient = useQueryClient();
  const open = useRef(false);

  const check = useCallback(
    () =>
      fetchMe().then(
        () => {
          queryClient.clear(); // nothing of the person before stays on the screen
          open.current = true;
          setEnded(false);
          setStatus('authenticated');
        },
        (error: unknown) => {
          open.current = false;
          setStatus(
            error instanceof ApiError && error.status === 401 ? 'unauthenticated' : 'error',
          );
        },
      ),
    [queryClient],
  );

  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!open.current) return;
      open.current = false;
      setEnded(true);
      setStatus('unauthenticated');
    });
    void check();
    return () => setUnauthorizedHandler(() => undefined);
  }, [check]);

  const signOut = useCallback(async () => {
    open.current = false;
    try {
      await logout();
    } catch (error) {
      // an ended session is signed out already; anything else leaves the session open, and the person must know
      if (!(error instanceof ApiError && error.status === 401)) {
        setStatus('error');
        return;
      }
    }
    queryClient.clear();
    setEnded(false);
    setStatus('unauthenticated');
  }, [queryClient]);

  const value = useMemo(() => ({ status, ended, check, signOut }), [status, ended, check, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
