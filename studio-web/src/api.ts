import type { Detail, Workspace } from './model.ts'

export class RequestError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, revision?: number, data?: FormData | object): Promise<T> {
  const headers: Record<string, string> = { 'X-Studio':'1' }
  const options: RequestInit = { headers, credentials:'same-origin', cache:'no-store' }
  if (revision !== undefined) {
    headers['X-Revision'] = String(revision)
    options.method = 'POST'
    if (data instanceof FormData) options.body = data
    else {
      headers['Content-Type'] = 'application/json'
      options.body = JSON.stringify(data)
    }
  }
  const response = await fetch('/api/' + path, options)
  if (!response.ok) {
    const result = await response.json().catch(() => null)
    const detail = typeof result?.detail === 'string' ? result.detail : ''
    throw new RequestError(detail || 'ทำรายการไม่สำเร็จ (' + response.status + ')', response.status)
  }
  return response.json()
}

export const readState = () => request<Workspace>('state')
export const write = (path: string, revision: number, data: FormData | object) =>
  request<Workspace>(path, revision, data)
export const readSheet = (id: string, name: string) =>
  request<Detail>('items/' + encodeURIComponent(id) + '/sheet?name=' + encodeURIComponent(name))

export const download = (url: string) => {
  const hyperlink = document.createElement('a')
  hyperlink.href = url
  hyperlink.download = ''
  document.body.appendChild(hyperlink)
  hyperlink.click()
  hyperlink.remove()
}
export const errorText = (error: unknown) => error instanceof RequestError
  ? error.message : 'การเชื่อมต่อขัดข้อง โปรดตรวจสถานะงานก่อนส่งคำสั่งซ้ำ'
