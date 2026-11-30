import { useEffect, useState } from 'react'
import { demoFetch } from './demo-api'

export type Entity = 'buildings' | 'units' | 'residents' | 'vehicles' | 'tasks'
export type Scalar = string | number | boolean | null | undefined
export type Row = Record<string, Scalar> & { id: number; updated_at: string }
export type Portfolio = { id: number; code: string; name: string; project: string | null; zone: string | null; group_name: string | null }
export type User = { id: number; username: string; display_name: string; role: 'admin' | 'operator' | 'viewer'; active: boolean; building_ids?: number[] }
export type Page<T> = { items: T[]; total: number; page: number; page_size: number }
export type Option = { id: number; label: string }
export type Bootstrap = { required: boolean; demo: boolean; company: string | null }
export type Audit = { id: number; actor: string; action: string; entity: string; label: string; fields: string; building_id: number | null; created_at: string }
export type BackupFile = { filename: string; bytes: number; kind: string; created_at: string }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export const message = (error: unknown) => error instanceof Error ? error.message : 'Đã xảy ra lỗi. Vui lòng thử lại.'

export function params(values: Record<string, Scalar>) {
  const search = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) search.set(key, String(value))
  })
  return search.size ? '?' + search.toString() : ''
}

type RequestOptions = { method?: string; body?: unknown; scope?: number[]; updated?: string; signal?: AbortSignal }

async function request(path: string, options: RequestOptions = {}) {
  const headers = new Headers({ 'X-Nonimake-Request': '1' })
  if (options.scope?.length) headers.set('X-Building-Scope', options.scope.join(','))
  if (options.updated) headers.set('If-Unmodified-Since', options.updated)
  let body: BodyInit | undefined
  if (options.body instanceof Blob) {
    body = options.body
  } else if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json')
    body = JSON.stringify(options.body)
  }
  let response: Response
  try {
    response = await demoFetch('/api' + path, { method: options.method, headers, body, signal: options.signal })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new Error('Không mở được bản dùng thử trên trình duyệt.')
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    if (response.status === 401 && !path.startsWith('/auth/login') && !path.startsWith('/auth/me')) {
      window.dispatchEvent(new Event('session-ended'))
    }
    throw new ApiError(response.status, data?.detail ?? 'Máy chủ không xử lý được yêu cầu.')
  }
  return response
}

export async function api<T>(path: string, options?: RequestOptions): Promise<T> {
  const response = await request(path, options)
  return response.status === 204 ? undefined as T : response.json()
}

export async function download(path: string, fallback: string, scope?: number[]) {
  const response = await request(path, { scope })
  const filename = response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] ?? fallback
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function useQuery<T>(path: string | null, scope: number[], revision = 0, keep = false) {
  const [data, setData] = useState<T>()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(Boolean(path))
  const key = scope.join(',')
  useEffect(() => {
    setError('')
    if (!keep) setData(undefined)
    setPending(Boolean(path))
    if (!path) return
    const abort = new AbortController()
    api<T>(path, { scope: key ? key.split(',').map(Number) : [], signal: abort.signal })
      .then(value => { if (!abort.signal.aborted) setData(value) })
      .catch(error => { if (!abort.signal.aborted) setError(message(error)) })
      .finally(() => { if (!abort.signal.aborted) setPending(false) })
    return () => abort.abort()
  }, [path, key, revision, keep])
  return { data, error, pending }
}

export function useDebounce(value: string, delay = 200) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setSettled(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])
  return settled
}

export const dateLabel = (value: string) => value ? new Intl.DateTimeFormat('vi-VN', {
  day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'Asia/Ho_Chi_Minh',
}).format(new Date(value.length === 10 ? value + 'T00:00:00+07:00' : value)) : '—'
export const dateTimeLabel = (value: string) => new Intl.DateTimeFormat('vi-VN', {
  day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh',
}).format(new Date(value))
export const countLabel = (value: number) => value.toLocaleString('vi-VN')
export const fold = (value: string) => value.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '').replaceAll('đ', 'd')
