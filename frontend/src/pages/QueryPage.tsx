import { ClearOutlined, SendOutlined } from '@ant-design/icons'
import { useMutation, useQuery } from '@tanstack/react-query'
import {
  Alert,
  Button,
  Form,
  Grid,
  Input,
  InputNumber,
  Progress,
  Segmented,
  Skeleton,
  Space,
  Tag,
} from 'antd'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { askQuestion } from '../api/rag'
import { listDocuments } from '../api/rag'
import { ApiError } from '../api/errors'
import { AnswerPanel } from '../components/AnswerPanel'
import { QueryHistoryPanel } from '../components/QueryHistoryPanel'
import { StateBlock } from '../components/StateBlock'
import {
  selectActiveEntry,
  useQueryHistoryStore,
} from '../stores/queryHistory'

const { TextArea } = Input

interface QueryForm {
  question: string
}

const TOP_K_PRESETS = [3, 5, 8, 10]

export function QueryPage() {
  const [form] = Form.useForm<QueryForm>()
  const [topK, setTopK] = useState<number>(5)
  const screens = Grid.useBreakpoint()

  // 历史记录保存在本地 store，切换路由/刷新后视图自动恢复。
  const entries = useQueryHistoryStore((state) => state.entries)
  const activeId = useQueryHistoryStore((state) => state.activeId)
  const addEntry = useQueryHistoryStore((state) => state.addEntry)
  const setActive = useQueryHistoryStore((state) => state.setActive)
  const removeEntry = useQueryHistoryStore((state) => state.removeEntry)
  const clearAll = useQueryHistoryStore((state) => state.clearAll)
  const activeEntry = useQueryHistoryStore(selectActiveEntry)
  const result = activeEntry?.result ?? null

  const documentsQuery = useQuery({
    queryKey: ['documents', 'active'],
    queryFn: ({ signal }) => listDocuments('active', signal),
    retry: false,
  })

  const mutation = useMutation({
    mutationFn: (values: QueryForm) =>
      askQuestion({ question: values.question.trim(), top_k: topK }),
    onSuccess: (data, values) => {
      addEntry({ question: values.question.trim(), topK, result: data })
    },
  })

  const handleSubmit = (values: QueryForm) => {
    mutation.mutate(values)
  }

  const handleClear = () => {
    mutation.reset()
    setActive(null)
    form.resetFields()
    form.setFieldValue('question', '')
  }

  const handleSelectHistory = (id: string) => {
    const entry = entries.find((item) => item.id === id)
    if (!entry) {
      return
    }
    mutation.reset()
    setActive(id)
    setTopK(entry.topK)
    form.setFieldsValue({ question: entry.question })
  }

  const handleClearAll = () => {
    mutation.reset()
    clearAll()
    form.resetFields()
    form.setFieldValue('question', '')
  }

  const noQuestion = Form.useWatch('question', form)
  const knowledgeBaseEmpty =
    documentsQuery.isSuccess && documentsQuery.data.documents.length === 0

  const errorMessage =
    mutation.error instanceof ApiError
      ? mutation.error.message
      : mutation.isError
        ? '查询失败，请稍后重试'
        : null
  const isForbidden =
    mutation.error instanceof ApiError && mutation.error.isForbidden

  return (
    <div style={{ display: 'grid', gap: 'var(--space-5)' }}>
      <header style={{ display: 'grid', gap: 'var(--space-1)' }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>单轮知识问答</h1>
        <p className="text-secondary" style={{ margin: 0 }}>
          基于已入库文档检索并回答，回答附带可核对的引用来源。历史记录保存在本地浏览器。
        </p>
      </header>

      {knowledgeBaseEmpty ? (
        <Alert
          type="info"
          showIcon
          message="知识库暂时为空"
          description={
            <span>
              请先上传 Markdown / HTML 文档并等待 ingestion 完成，再回来提问。
              <Link to="/documents" style={{ marginLeft: 'var(--space-2)' }}>
                前往知识库上传
              </Link>
            </span>
          }
        />
      ) : null}

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: screens.lg ? 'minmax(0, 1fr) 300px' : '1fr',
          gap: 'var(--space-4)',
          alignItems: 'start',
        }}
      >
        <div style={{ display: 'grid', gap: 'var(--space-4)', minWidth: 0 }}>
          <section className="panel" style={{ padding: 'var(--space-4)' }}>
            <Form<QueryForm>
              form={form}
              layout="vertical"
              requiredMark={false}
              onFinish={handleSubmit}
            >
              <Form.Item
                label="问题"
                name="question"
                rules={[
                  {
                    required: true,
                    whitespace: true,
                    message: '请输入问题',
                  },
                  { max: 4000, message: '问题不能超过 4000 个字符' },
                ]}
              >
                <TextArea
                  rows={4}
                  maxLength={4000}
                  showCount
                  placeholder="例如：这份文档的核心结论是什么？"
                  aria-label="问题输入"
                />
              </Form.Item>

              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  gap: 'var(--space-3)',
                  alignItems: 'flex-end',
                  justifyContent: 'space-between',
                }}
              >
                <Space direction="vertical" size={4}>
                  <span className="section-title">检索条数 top_k（1～50）</span>
                  <Space wrap>
                    <InputNumber
                      min={1}
                      max={50}
                      value={topK}
                      onChange={(value) =>
                        setTopK(typeof value === 'number' ? value : 5)
                      }
                      aria-label="top_k"
                      style={{ width: 88 }}
                    />
                    <Segmented
                      options={TOP_K_PRESETS.map((value) => ({
                        label: `${value}`,
                        value,
                      }))}
                      value={TOP_K_PRESETS.includes(topK) ? topK : undefined}
                      onChange={(value) => setTopK(value as number)}
                      aria-label="常用 top_k 预设"
                    />
                  </Space>
                </Space>

                <Space>
                  <Button
                    icon={<ClearOutlined />}
                    onClick={handleClear}
                    disabled={mutation.isPending}
                  >
                    清空结果
                  </Button>
                  <Button
                    type="primary"
                    htmlType="submit"
                    icon={<SendOutlined />}
                    loading={mutation.isPending}
                    disabled={!noQuestion?.trim()}
                  >
                    提交问题
                  </Button>
                </Space>
              </div>
            </Form>
          </section>

          {mutation.isPending ? (
            <section
              className="panel"
              style={{ padding: 'var(--space-4)' }}
              aria-busy="true"
              aria-label="正在生成回答"
            >
              <Progress
                percent={100}
                status="active"
                showInfo={false}
                strokeLinecap="butt"
              />
              <div style={{ marginTop: 'var(--space-3)' }}>
                <Skeleton active paragraph={{ rows: 5 }} />
              </div>
            </section>
          ) : null}

          {errorMessage && !mutation.isPending ? (
            <StateBlock
              variant={isForbidden ? 'forbidden' : 'error'}
              title={isForbidden ? '无权限发起问答' : '查询失败'}
              description={
                isForbidden
                  ? '当前账号在该组织中没有问答权限，请联系管理员。'
                  : errorMessage
              }
              onRetry={() => mutation.mutate(form.getFieldsValue())}
              retryText="重新提交"
            />
          ) : null}

          {result && !mutation.isPending ? (
            <section className="panel" style={{ padding: 'var(--space-4)' }}>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  gap: 'var(--space-2)',
                  marginBottom: 'var(--space-3)',
                  flexWrap: 'wrap',
                }}
              >
                <Tag
                  className="mono"
                  style={{
                    borderColor: 'var(--color-border)',
                    color: 'var(--color-text-secondary)',
                    borderRadius: 'var(--radius-sm)',
                    margin: 0,
                  }}
                >
                  命中 {result.retrieved_chunk_ids?.length ?? 0} 个 chunk
                </Tag>
                <Tag
                  className="mono"
                  style={{
                    borderColor: result.refused
                      ? 'var(--color-warning)'
                      : 'var(--color-success)',
                    color: result.refused
                      ? 'var(--color-warning)'
                      : 'var(--color-success)',
                    borderRadius: 'var(--radius-sm)',
                    margin: 0,
                  }}
                >
                  {result.refused ? 'refused=true' : 'refused=false'}
                </Tag>
              </div>
              <AnswerPanel result={result} />
            </section>
          ) : null}
        </div>

        <QueryHistoryPanel
          entries={entries}
          activeId={activeId}
          onSelect={handleSelectHistory}
          onRemove={removeEntry}
          onClearAll={handleClearAll}
        />
      </div>
    </div>
  )
}
