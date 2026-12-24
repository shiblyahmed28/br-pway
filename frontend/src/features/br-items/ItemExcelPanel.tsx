import { App as AntApp, Button, Modal, Switch, Upload } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { downloadItemTemplate, useImportItems, type ItemImportReport } from '@/api/brItems';
import { errorText } from '@/api/errors';
import { BR_ITEMS_NS } from './i18n';

/** Item master from Excel with the BR columns: download the template, check the file, then save it (D-BR-058). */
export function ItemExcelPanel({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation(BR_ITEMS_NS);
  const { message } = AntApp.useApp();
  const [checkOnly, setCheckOnly] = useState(true);
  const [report, setReport] = useState<ItemImportReport | null>(null);
  const upload = useImportItems();
  const onFile = (file: File) => {
    upload.mutate(
      { file, checkOnly },
      { onSuccess: setReport, onError: (error) => void message.error(errorText(error)) },
    );
    return false;
  };
  return (
    <Modal open={open} onCancel={onClose} footer={null} title={t('excel.title')}>
      <p>{t('excel.hint')}</p>
      <p>
        <Button onClick={() => void downloadItemTemplate()}>{t('excel.template')}</Button>
      </p>
      <p>
        <Switch checked={checkOnly} onChange={setCheckOnly} aria-label={t('excel.checkOnly')} />{' '}
        {t('excel.checkOnly')}
      </p>
      <Upload accept=".xlsx" showUploadList={false} beforeUpload={onFile}>
        <Button type="primary" loading={upload.isPending}>
          {t('excel.upload')}
        </Button>
      </Upload>
      {report && (
        <div role="status" style={{ marginTop: 12 }}>
          {report.errors.length === 0
            ? report.saved
              ? t('excel.saved', { n: report.created })
              : t('excel.ok', { n: report.rows })
            : t('excel.errors', { n: report.errors.length })}
          <ul>
            {report.errors.map((e, i) => (
              <li key={i}>{t('excel.row', { row: e.row, field: e.field, code: e.code })}</li>
            ))}
          </ul>
        </div>
      )}
    </Modal>
  );
}
