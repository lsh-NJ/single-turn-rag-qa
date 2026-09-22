import type { components } from './openapi'

/** 从后端 OpenAPI 生成的类型别名，避免前端手写重复契约。 */
export type UserOut = components['schemas']['UserOut']
export type TokenOut = components['schemas']['TokenOut']
export type RegisterRequest = components['schemas']['RegisterRequest']
export type RagQueryRequest = components['schemas']['RagQueryRequest']
export type RagAnswerResponse = components['schemas']['RagAnswerResponse']
export type RagCitation = components['schemas']['RagCitationOut']
export type RagChunk = components['schemas']['RagChunkOut']
export type RagDocument = components['schemas']['RagDocumentOut']
export type RagDocumentListResponse =
  components['schemas']['RagDocumentListResponse']
export type RagDocumentUploadResponse =
  components['schemas']['RagDocumentUploadResponse']
export type RagIngestionJob = components['schemas']['RagIngestionJobResponse']
export type IngestionJobStatus = RagIngestionJob['status']
export type DocumentStatus = RagDocument['status']

export type { components, paths } from './openapi'
