import { useState, type FormEvent } from 'react'
import { apiRequest } from '../api/client'
import type { LoginRequest, LoginResponse, RegisterRequest, UserDTO } from '../api/types'

export default function AuthPanel({ onLogin, notice }: {
  onLogin: (login: LoginResponse) => void
  notice: string
}) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [account, setAccount] = useState('')
  const [registered, setRegistered] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const isLogin = mode === 'login'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const password = String(fields.get('password') ?? '')
    setError('')
    setPending(true)
    try {
      if (isLogin) {
        const body: LoginRequest = { account: String(fields.get('account') ?? '').trim(), password }
        onLogin(await apiRequest<LoginResponse>('/auth/login', { method: 'POST', body }))
      } else {
        const body: RegisterRequest = {
          student_no: String(fields.get('student_no') ?? '').trim(),
          email: String(fields.get('email') ?? '').trim(),
          username: String(fields.get('username') ?? '').trim(),
          password,
        }
        const user = await apiRequest<UserDTO>('/auth/register', { method: 'POST', body })
        setAccount(user.email)
        setRegistered(true)
        setMode('login')
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : '请求失败，请重试。')
    } finally {
      setPending(false)
    }
  }

  return (
    <div className="auth-panel">
      <h3>{isLogin ? '登录校园账号' : '注册校园账号'}</h3>
      {notice && !registered && <p role="status">{notice}</p>}
      {registered && <p role="status">账号已注册，请输入密码登录。</p>}
      <form key={mode} className="form-stack" onSubmit={submit}>
        {isLogin ? (
          <label>邮箱或学号
            <input name="account" defaultValue={account} autoComplete="username" required maxLength={128} />
          </label>
        ) : (
          <>
            <label>学号<input name="student_no" autoComplete="off" required maxLength={32} pattern="[A-Za-z0-9_\-]+" title="仅限英文字母、数字、下划线和连字符" /></label>
            <label>邮箱<input name="email" type="email" autoComplete="email" required maxLength={128} /></label>
            <label>用户名<input name="username" autoComplete="nickname" required maxLength={64} /></label>
          </>
        )}
        <label>密码
          <input name="password" type="password" minLength={isLogin ? 1 : 8} maxLength={128}
            autoComplete={isLogin ? 'current-password' : 'new-password'} required />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="control-row">
          <button className="primary" disabled={pending}>{pending ? '提交中…' : isLogin ? '登录' : '注册'}</button>
          <button type="button" disabled={pending} onClick={() => {
            setMode(isLogin ? 'register' : 'login')
            setError('')
            setRegistered(false)
          }}>{isLogin ? '创建账号' : '返回登录'}</button>
        </div>
      </form>
    </div>
  )
}
