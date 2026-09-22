import { apiRequest } from './client'
import type {
  DocumentStatus,
  RagAnswerResponse,
  RagChunk,
  RagDocument,
  RagDocumentListResponse,
  RagDocumentUploadResponse,
  RagIngestionJob,
  RagQueryRequest,
} from './types'

/** POST /rag/documents：multipart 上传，返回 202 与 ingestion job。 */
export function uploadDocument(
  file: File,
  signal?: AbortSignal,
): Promise<RagDocumentUploadResponse> {
  const formData = new FormData()
  formData.append('file', file)
  return apiRequest<RagDocumentUploadResponse>('/rag/documents', {
    method: 'POST',
    formData,
    signal,
  })
}

/** GET /rag/documents?status=active */
export function listDocuments(
  status?: DocumentStatus,
  signal?: AbortSignal,
): Promise<RagDocumentListResponse> {
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  return apiRequest<RagDocumentListResponse>(`/rag/documents${query}`, {
    signal,
  })
}

export function getDocument(
  documentId: string,
  signal?: AbortSignal,
): Promise<RagDocument> {
  return apiRequest<RagDocument>(
    `/rag/documents/${encodeURIComponent(documentId)}`,
    { signal },
  )
}

export function deleteDocument(
  documentId: string,
  signal?: AbortSignal,
): Promise<void> {
  return apiRequest<void>(
    `/rag/documents/${encodeURIComponent(documentId)}`,
    { method: 'DELETE', signal },
  )
}

/** GET /rag/chunks/{chunk_id}：按引用回溯片段原文。 */
export function getChunk(
  chunkId: string,
  signal?: AbortSignal,
): Promise<RagChunk> {
  return apiRequest<RagChunk>(
    `/rag/chunks/${encodeURIComponent(chunkId)}`,
    { signal },
  )
}

/** GET /rag/documents/ingestion-jobs/{job_id} */
export function getIngestionJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<RagIngestionJob> {
  return apiRequest<RagIngestionJob>(
    `/rag/documents/ingestion-jobs/${encodeURIComponent(jobId)}`,
    { signal },
  )
}

/** POST /rag/documents/ingestion-jobs/{job_id}/retry */
export function retryIngestionJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<RagIngestionJob> {
  return apiRequest<RagIngestionJob>(
    `/rag/documents/ingestion-jobs/${encodeURIComponent(jobId)}/retry`,
    { method: 'POST', signal },
  )
}

/** POST /rag/query：单轮问答。refused=true 属于正常业务响应。 */
export function askQuestion(
  payload: RagQueryRequest,
  signal?: AbortSignal,
): Promise<RagAnswerResponse> {
  return apiRequest<RagAnswerResponse>('/rag/query', {
    method: 'POST',
    body: payload,
    signal,
    // 后端 LLM 读取超时为 60s，前端留出余量避免无限等待。
    timeoutMs: 120_000,
  })
}
