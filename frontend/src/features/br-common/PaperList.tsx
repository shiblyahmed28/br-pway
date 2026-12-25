import { App as AntApp, Button } from 'antd';
import { errorText } from '@/api/errors';
import { attachmentDownloadUrl } from '@/api/files';

export interface Paper {
  id: string;
  name: string;
}

/** The papers of a document; a click opens one through core's short-lived link. */
export function PaperList({ papers }: { papers: Paper[] }) {
  const { message } = AntApp.useApp();
  const open = async (id: string) => {
    try {
      const { url } = await attachmentDownloadUrl(id);
      const link = document.createElement('a');
      link.href = url;
      link.rel = 'noopener';
      link.download = '';
      link.click();
    } catch (error) {
      message.error(errorText(error));
    }
  };
  if (papers.length === 0) return <p>—</p>;
  return (
    <ul>
      {papers.map((p) => (
        <li key={p.id}>
          <Button type="link" size="small" onClick={() => void open(p.id)}>
            {p.name}
          </Button>
        </li>
      ))}
    </ul>
  );
}
