import { Head } from './parts';
import { WaitingList } from './WaitingList';
import { useWords } from './words';

export default function ApprovalsPage() {
  const { t } = useWords();
  return (
    <>
      <Head title={t('approve.list')} />
      <div className="br-m-body">
        <WaitingList />
      </div>
    </>
  );
}
