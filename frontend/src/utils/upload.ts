/**
 * 上传文件的前端预校验。
 *
 * 这些常量必须与后端 `app/services/rag_ingestion_service.py` 保持一致：
 * - MAX_UPLOAD_BYTES = 5 * 1024 * 1024
 * - SUPPORTED_EXTENSIONS = {.md, .markdown, .html, .htm}
 * 前端预校验只是为了更快反馈，真正的约束仍然由后端执行。
 */

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024
export const SUPPORTED_EXTENSIONS = ['.md', '.markdown', '.html', '.htm']

export type UploadValidationResult =
  | { ok: true }
  | { ok: false; message: string }

export function getFileExtension(filename: string): string {
  const index = filename.lastIndexOf('.')
  return index >= 0 ? filename.slice(index).toLowerCase() : ''
}

export function validateUploadFile(file: {
  name: string
  size: number
}): UploadValidationResult {
  if (!file.name || !file.name.trim()) {
    return { ok: false, message: '上传文件必须包含文件名' }
  }

  if (file.size <= 0) {
    return { ok: false, message: '上传文件不能为空' }
  }

  if (file.size > MAX_UPLOAD_BYTES) {
    return { ok: false, message: '上传文件不能超过 5 MB' }
  }

  if (!SUPPORTED_EXTENSIONS.includes(getFileExtension(file.name))) {
    return {
      ok: false,
      message: `暂不支持该文件类型，仅支持: ${SUPPORTED_EXTENSIONS.join(', ')}`,
    }
  }

  return { ok: true }
}
