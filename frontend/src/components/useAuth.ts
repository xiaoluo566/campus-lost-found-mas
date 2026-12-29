import { useCallback, useEffect, useState } from 'react'
import { ApiError, apiRequest } from '../api/client'
import type { LoginResponse, UserDTO } from '../api/types'

const TOKEN_KEY = 'campus-lost-found.session.v1'

function readToken() {
  try {
    return sessionStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

function saveToken(token: string | null) {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token)
    else sessionStorage.removeItem(TOKEN_KEY)
  } catch {
    return
  }
}

export function useAuth() {
  const [savedToken] = useState(readToken)
  const [checking, setChecking] = useState(Boolean(savedToken))
  const [session, setSession] = useState<{ token: string; user: UserDTO } | null>(null)
  const [notice, setNotice] = useState('')

  useEffect(() => {
    if (!savedToken) return
    const controller = new AbortController()
    const { signal } = controller
    void apiRequest<UserDTO>('/auth/me', { token: savedToken, signal }).then(
      user => {
        if (!signal.aborted) setSession({ token: savedToken, user })
      },
      (error: unknown) => {
        if (signal.aborted) return
        if (error instanceof ApiError && error.status === 401) {
          saveToken(null)
          setNotice('登录已失效，请重新登录。')
        } else {
          setNotice('暂时无法恢复登录，请重新登录。')
        }
      },
    ).finally(() => {
      if (!signal.aborted) setChecking(false)
    })
    return () => controller.abort()
  }, [savedToken])

  function signIn({ access_token: token, user }: LoginResponse) {
    saveToken(token)
    setSession({ token, user })
    setNotice('')
  }

  const signOut = useCallback((message = '') => {
    saveToken(null)
    setSession(null)
    setNotice(message)
  }, [])

  return { session, checking, notice, signIn, signOut }
}
