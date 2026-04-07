/** src/utils/download.ts — 浏览器文件下载辅助 */
import type { AxiosResponse } from 'axios'

function parseFilename(contentDisposition?: string) {
  if (!contentDisposition) return null

  const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8Match?.[1]) {
    return decodeURIComponent(utf8Match[1])
  }

  const plainMatch = contentDisposition.match(/filename="?([^"]+)"?/i)
  return plainMatch?.[1] ?? null
}

export function downloadBlobResponse(response: AxiosResponse<Blob>, fallbackFilename: string) {
  const filename = parseFilename(response.headers['content-disposition']) ?? fallbackFilename
  const blobUrl = window.URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = blobUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(blobUrl)
}
