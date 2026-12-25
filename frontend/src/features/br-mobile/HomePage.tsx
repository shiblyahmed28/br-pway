import { useMyScope } from '@/api/brScope';
import { LoadingState } from '@/components/states';
import OfficerHome from './OfficerHome';
import RequesterHome from './RequesterHome';
import StoreHome from './StoreHome';
import { homeOf } from './homeOf';

/** The home screen follows the person's highest role: requester, store, or monitoring office. */
export default function HomePage() {
  const scope = useMyScope();
  if (scope.isLoading) return <LoadingState />;
  const home = homeOf(scope.data);
  if (home === 'requester') return <RequesterHome />;
  return home === 'store' ? <StoreHome /> : <OfficerHome />;
}
