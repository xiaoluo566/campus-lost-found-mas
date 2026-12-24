import { useEffect, useRef, useState } from 'react'
import { ApiError, apiRequest } from '../api/client'

type OnExpired = (message: string) => void
const expiredNotice = '登录已失效，请重新登录。'

function asError(error: unknown) {
  return error instanceof Error ? error : new Error('请求失败，请重试。')
}

export function useResource<T>(path: string | null, token?: string, onExpired?: OnExpired) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<{ path: string; token?: string; version: number; data?: T; error?: Error }>()

  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    const { signal } = controller
    void apiRequest<T>(path, { token, signal }).then(
      data => { if (!signal.aborted) setResult({ path, token, version, data }) },
      (error: unknown) => {
        if (signal.aborted) return
        if (error instanceof ApiError && error.status === 401 && onExpired) onExpired(expiredNotice)
        else setResult({ path, token, version, error: asError(error) })
      },
    )
    return () => controller.abort()
  }, [path, token, version, onExpired])

  const current = result?.path === path && result.token === token && result.version === version ? result : undefined
  return { data: current?.data, error: current?.error, loading: Boolean(path) && !current,
    refresh: () => setVersion(current => current + 1) }
}

export function useApiAction(token?: string, onExpired?: OnExpired) {
  const request = useRef<AbortController | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<Error>()
  useEffect(() => () => request.current?.abort(), [])

  async function run<T>(path: string, options: Parameters<typeof apiRequest>[1]): Promise<T | undefined> {
    if (request.current) return
    const controller = new AbortController()
    const { signal } = controller
    request.current = controller
    setPending(true)
    setError(undefined)
    try {
      const result = await apiRequest<T>(path, { ...options, token, signal })
      return signal.aborted ? undefined : result
    } catch (failure) {
      if (signal.aborted) return
      if (failure instanceof ApiError && failure.status === 401 && onExpired) onExpired(expiredNotice)
      else setError(asError(failure))
    } finally {
      request.current = null
      if (!signal.aborted) setPending(false)
    }
  }

  return { pending, error, run, clearError: () => setError(undefined) }
}

export function ApiFeedback({ loading, error, onRetry }: { loading?: boolean; error?: Error; onRetry?: () => void }) {
  if (loading) return <p role="status">正在加载…</p>
  if (!error) return null
  if (error instanceof ApiError && (error.status === 501 || error.code === 50100)) {
    return <div className="module-notice" role="status">
      <p>后端接口尚未开放，暂时无法使用此功能。</p>
      {onRetry && <button type="button" className="secondary" onClick={onRetry}>重新加载</button>}
    </div>
  }
  return <div className="control-row">
    <p className="error" role="alert">{error.message}</p>
    {onRetry && <button type="button" className="secondary" onClick={onRetry}>重试</button>}
  </div>
}

const dateTime = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })

export function formatDateTime(value: string) {
  const date = new Date(value)
  return Number.isFinite(date.getTime()) ? dateTime.format(date) : value
}
