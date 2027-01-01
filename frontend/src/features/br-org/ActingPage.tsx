import { DateField } from '@/components/ui/DateField';
import {
  Alert,
  App as AntApp,
  Button,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Table,
  Tag,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { ActingRow } from '@/api/brActing';
import { useActing, useActingOptions, useEndActing, useNameActing } from '@/api/brActing';
import { errorText } from '@/api/errors';
import { ErrorState, LoadingState } from '@/components/states';
import { formatDay } from '@/features/br-common/date';
import { BR_ORG_NS, registerBrOrgStrings } from './i18n';
import './br-org.css';

registerBrOrgStrings();

interface Values {
  post: string;
  person: string;
  starts_on: string;
  ends_on: string;
  reason: string;
}

const COLOR = { NOW: 'blue', PLANNED: 'gold', OVER: 'default' } as const;

/** Who acts for whom, from when to when. The Admin and the officer one level up name them (docs/WORKFLOW.md). */
export function ActingPage() {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const bn = i18n.language === 'bn';
  const rows = useActing();
  const options = useActingOptions();
  const nameActing = useNameActing();
  const endActing = useEndActing();
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm<Values>();
  const pick = (b: string, e: string) => (bn ? b : e);

  if (rows.isLoading) return <LoadingState />;
  if (rows.isError)
    return <ErrorState title={errorText(rows.error)} onRetry={() => void rows.refetch()} />;

  const submit = async (v: Values) => {
    const [post = '', office = ''] = v.post.split('|');
    try {
      await nameActing.mutateAsync({
        office,
        post,
        person: v.person,
        starts_on: v.starts_on,
        ends_on: v.ends_on,
        reason: v.reason,
      });
      void message.success(t('acting.saved'));
      setOpen(false);
      form.resetFields();
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const end = async (id: string) => {
    try {
      await endActing.mutateAsync(id);
      void message.success(t('acting.ended'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  const columns: ColumnsType<ActingRow> = [
    {
      title: t('acting.post'),
      render: (_, r) => `${t(`post.${r.post}`)}, ${pick(r.office_name_bn, r.office_name_en)}`,
    },
    { title: t('acting.person'), render: (_, r) => <b>{pick(r.person_bn, r.person_en)}</b> },
    {
      title: t('acting.absent'),
      render: (_, r) => pick(r.absent_bn, r.absent_en) || t('acting.vacant'),
    },
    {
      title: t('acting.days'),
      render: (_, r) =>
        `${formatDay(r.starts_on, i18n.language)} – ${formatDay(r.ends_on, i18n.language)}`,
    },
    { title: t('acting.reason'), dataIndex: 'reason' },
    {
      title: t('acting.state'),
      render: (_, r) => <Tag color={COLOR[r.state]}>{t(`acting.states.${r.state}`)}</Tag>,
    },
    {
      title: '',
      render: (_, r) =>
        r.may_end && (
          <Popconfirm
            title={t('acting.endAsk')}
            okText={t('acting.end')}
            cancelText={t('form.cancel')}
            onConfirm={() => void end(r.id)}
          >
            <Button size="small">{t('acting.end')}</Button>
          </Popconfirm>
        ),
    },
  ];

  const posts = options.data?.posts ?? [];
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date());
  const required = [{ required: true, message: t('form.required') }];
  return (
    <div className="br-org">
      <div className="br-org-crumb">{t('acting.breadcrumb')}</div>
      <div className="br-org-top">
        <div>
          <h1>{t('acting.title')}</h1>
          <p className="br-org-sub">{t('acting.subtitle')}</p>
        </div>
        {posts.length > 0 && (
          <Button type="primary" onClick={() => setOpen(true)}>
            {t('acting.new')}
          </Button>
        )}
      </div>
      {options.data && posts.length === 0 && (
        <Alert type="info" showIcon title={t('acting.noPosts')} />
      )}
      <Table
        rowKey="id"
        size="small"
        columns={columns}
        dataSource={rows.data ?? []}
        scroll={{ x: 900 }}
        locale={{ emptyText: t('acting.empty') }}
        pagination={{ pageSize: 25, hideOnSinglePage: true }}
      />
      <Modal
        open={open}
        title={t('acting.new')}
        onCancel={() => setOpen(false)}
        onOk={() => form.submit()}
        okText={t('form.save')}
        cancelText={t('form.cancel')}
        confirmLoading={nameActing.isPending}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={(v) => void submit(v)}>
          <Form.Item name="post" label={t('acting.post')} rules={required}>
            <Select
              showSearch
              optionFilterProp="label"
              options={posts.map((p) => ({
                value: `${p.post}|${p.office}`,
                label: `${t(`post.${p.post}`)}, ${pick(p.office_name_bn, p.office_name_en)}`,
              }))}
            />
          </Form.Item>
          <Form.Item name="person" label={t('acting.person')} rules={required}>
            <Select
              showSearch
              optionFilterProp="label"
              options={(options.data?.people ?? []).map((p) => ({
                value: p.id,
                label: `${pick(p.name_bn, p.name_en)} · ${pick(p.designation_bn, p.designation_en)}, ${pick(p.office_name_bn, p.office_name_en)}`,
              }))}
            />
          </Form.Item>
          <div className="br-org-grid">
            <Form.Item name="starts_on" label={t('acting.from')} rules={required}>
              <DateField min={today} />
            </Form.Item>
            <Form.Item
              name="ends_on"
              label={t('acting.to')}
              dependencies={['starts_on']}
              rules={[
                ...required,
                ({ getFieldValue }) => ({
                  validator: (_, value: string) =>
                    !value || value >= String(getFieldValue('starts_on') ?? '')
                      ? Promise.resolve()
                      : Promise.reject(new Error(t('acting.endBeforeStart'))),
                }),
              ]}
            >
              <DateField min={today} />
            </Form.Item>
          </div>
          <Form.Item name="reason" label={t('acting.reason')} rules={required}>
            <Input maxLength={300} />
          </Form.Item>
          <p className="br-org-note">{t('acting.note')}</p>
        </Form>
      </Modal>
    </div>
  );
}

export default ActingPage;
