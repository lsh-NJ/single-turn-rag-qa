import { InboxOutlined } from '@ant-design/icons'
import { App, Progress, Upload } from 'antd'
import type { UploadProps } from 'antd'
import { useState } from 'react'

import { ApiError } from '../api/errors'
import { uploadDocument } from '../api/rag'
import type { RagDocumentUploadResponse } from '../api/types'
import {
  MAX_UPLOAD_BYTES,
  SUPPORTED_EXTENSIONS,
  validateUploadFile,
} from '../utils/upload'

const { Dragger } = Upload

interface UploadPanelProps {
  onUploaded: (response: RagDocumentUploadResponse) => void
}

/**
 * 文档上传。
 * - 前端先做一次文件类型/大小/空文件预校验；
 * - 上传成功后只返回 202 与 job，立即交给父组件展示真实 ingestion 状态，
 *   绝不假装已经完成解析。
 */
export function UploadPanel({ onUploaded }: UploadPanelProps) {
  const { message } = App.useApp()
  const [uploading, setUploading] = useState(false)

  const props: UploadProps = {
    name: 'file',
    multiple: false,
    showUploadList: false,
    accept: SUPPORTED_EXTENSIONS.join(','),
    beforeUpload: (file) => {
      const result = validateUploadFile({ name: file.name, size: file.size })
      if (!result.ok) {
        message.error(result.message)
        return Upload.LIST_IGNORE
      }
      return true
    },
    customRequest: async ({ file, onSuccess, onError, onProgress }) => {
      const realFile = file as File
      setUploading(true)
      onProgress?.({ percent: 0 })
      try {
        const response = await uploadDocument(realFile)
        onProgress?.({ percent: 100 })
        onSuccess?.(response)
        onUploaded(response)
        message.success(`已接收「${response.filename}」，正在排队处理`)
      } catch (error) {
        const text =
          error instanceof ApiError ? error.message : '上传失败，请稍后重试'
        onError?.(error instanceof Error ? error : new Error(text))
        message.error(text)
      } finally {
        setUploading(false)
      }
    },
  }

  return (
    <div style={{ display: 'grid', gap: 'var(--space-2)' }}>
      <Dragger
        {...props}
        style={{ padding: 'var(--space-3)', background: 'var(--color-bg-elevated)' }}
        aria-label="上传文档"
      >
        <p style={{ margin: 0, color: 'var(--color-primary)', fontSize: 24 }}>
          <InboxOutlined aria-hidden />
        </p>
        <p style={{ margin: 'var(--space-2) 0 0', color: 'var(--color-text)' }}>
          点击或拖拽文件到此处上传
        </p>
        <p className="text-secondary" style={{ margin: 'var(--space-1) 0 0' }}>
          支持 {SUPPORTED_EXTENSIONS.join(' / ')}，单文件不超过{' '}
          {Math.round(MAX_UPLOAD_BYTES / 1024 / 1024)} MB
        </p>
      </Dragger>
      {uploading ? (
        <div>
          <Progress
            percent={100}
            status="active"
            showInfo={false}
            strokeLinecap="butt"
            aria-label="正在上传"
          />
          <span className="text-secondary">正在上传文件…</span>
        </div>
      ) : null}
    </div>
  )
}
