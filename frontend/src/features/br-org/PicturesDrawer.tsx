import { App as AntApp, Button, Drawer, Image, Popconfirm, Upload } from 'antd';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import type { EmployeeRow, PictureKind } from '@/api/brOrg';
import { useClearPicture, useSetPicture } from '@/api/brOrg';
import { errorText } from '@/api/errors';
import { attachmentDownloadUrl } from '@/api/files';
import { BR_ORG_NS } from './i18n';

export const PICTURE_TYPES = 'image/png,image/jpeg,image/webp';
const KINDS: PictureKind[] = ['photo', 'signature'];

function Picture({ id, alt }: { id: string; alt: string }) {
  const link = useQuery({
    queryKey: ['br-org', 'picture', id],
    queryFn: () => attachmentDownloadUrl(id),
    staleTime: 30_000,
    meta: { silent: true },
  });
  return link.data ? <Image src={link.data.url} alt={alt} height={96} /> : null;
}

/** Photo and signature of one person; the signature is printed on the challans they sign (`br.hrm.manage`). */
export function PicturesDrawer({
  employee,
  onClose,
}: {
  employee: EmployeeRow | null;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const set = useSetPicture();
  const clear = useClearPicture();

  const act = async (work: Promise<unknown>, done: string) => {
    try {
      await work;
      void message.success(done);
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  return (
    <Drawer
      open={employee !== null}
      onClose={onClose}
      size={460}
      title={
        <div>
          <div>{t('pictures.title')}</div>
          <div className="br-org-sub">
            {employee && (i18n.language === 'bn' ? employee.name_bn : employee.name_en)}
          </div>
        </div>
      }
    >
      <p className="br-org-note">{t('pictures.hint')}</p>
      {employee &&
        KINDS.map((kind) => {
          const id = employee[`${kind}_id`];
          return (
            <section key={kind}>
              <h3>{t(`pictures.${kind}`)}</h3>
              {id ? <Picture id={id} alt={t(`pictures.${kind}`)} /> : <p>{t('pictures.none')}</p>}
              <div className="br-org-filters">
                <Upload
                  accept={PICTURE_TYPES}
                  showUploadList={false}
                  beforeUpload={(file) => {
                    void act(set.mutateAsync({ id: employee.id, kind, file }), t('pictures.saved'));
                    return false;
                  }}
                >
                  <Button loading={set.isPending && set.variables.kind === kind}>
                    {t(`pictures.choose.${kind}`)}
                  </Button>
                </Upload>
                {id && (
                  <Popconfirm
                    title={t('pictures.removeAsk')}
                    onConfirm={() =>
                      void act(clear.mutateAsync({ id: employee.id, kind }), t('pictures.removed'))
                    }
                  >
                    <Button danger>{t('pictures.remove')}</Button>
                  </Popconfirm>
                )}
              </div>
            </section>
          );
        })}
    </Drawer>
  );
}
