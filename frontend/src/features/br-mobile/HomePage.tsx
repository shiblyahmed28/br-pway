import { useMyScope } from '@/api/brScope';
import { LoadingState } from '@/components/states';
import OfficerHome from './OfficerHome';
import RequesterHome from './RequesterHome';
import StoreHome from './StoreHome';
import { ListState } from './parts';
import { homeOf } from './homeOf';

/** The home screen follows the person's highest role: requester, store, or monitoring office. */
export default function HomePage() {
  const scope = useMyScope();
  if (scope.isLoading) return <LoadingState />;
  if (!scope.data)
    return (
      <div className="br-m-body">
        <ListState query={scope} empty={false} text="" />
      </div>
    ); // who this is, is not known: no home of somebody else
  const home = homeOf(scope.data);
  if (home === 'requester') return <RequesterHome />;
  return home === 'store' ? <StoreHome /> : <OfficerHome />;
}
