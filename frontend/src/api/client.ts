import type { ApiResponse } from './types'

export class ApiError extends Error {
  readonly status: number
  readonly code: number

  constructor(status: number, code: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

type ApiOptions = Omit<RequestInit, 'body'> & {
  token?: string
  body?: unknown
}

async function unwrap<T>(response: Response): Promise<T> {
  const { status, ok } = response
  const fallback = ok ? '接口响应格式异常' : `请求失败（HTTP ${status}）`
  let result: ApiResponse<T>
  try {
    result = await response.json()
  } catch {
    throw new ApiError(status, -1, fallback)
  }

  if (!result || typeof result.code !== 'number' || typeof result.message !== 'string') {
    throw new ApiError(status, -1, fallback)
  }
  if (!ok || result.code !== 0) {
    throw new ApiError(status, result.code, result.message || fallback)
  }
  if (!('data' in result)) throw new ApiError(status, -1, fallback)
  return result.data
}

export async function apiRequest<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { body, token, ...init } = options
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const isForm = body instanceof FormData
  if (isForm) headers.delete('Content-Type')
  else if (body !== undefined) headers.set('Content-Type', 'application/json')

  const payload = isForm ? body : JSON.stringify(body)
  const url = '/api/v1/' + path.replace(/^\/+/, '')
  try {
    const response = await fetch(url, { ...init, headers, body: payload })
    return unwrap<T>(response)
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError(0, -1, '无法连接后端，请检查网络或服务状态')
  }
}
