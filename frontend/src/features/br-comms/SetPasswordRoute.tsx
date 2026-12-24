import { useParams } from 'react-router';
import { useAuth } from '@/auth/AuthProvider';
import { SetPasswordPage } from './SetPasswordPage';

/** The public route `/br/set-password[/<token>]` (UPSTREAM-002): nobody is signed in, "Sign in" starts the usual flow. */
export function Component() {
  const { token } = useParams();
  const { signIn } = useAuth();
  return <SetPasswordPage token={token ?? ''} onSignIn={() => void signIn('/')} />;
}
