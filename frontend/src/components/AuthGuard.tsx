/** src/components/AuthGuard.tsx — 路由鉴权守卫 */
import { useEffect, useState } from 'react'
import { Outlet, useNavigate } from 'react-router-dom'
import { Spin } from 'antd'
import { authApi } from '../api/auth'
import { useAuthStore } from '../stores/useAuthStore'

export function AuthGuard() {
  const { setUser } = useAuthStore()
  const [checking, setChecking] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const code = params.get('code')

    const doCheck = async () => {
      try {
        if (code) {
          // 飞书工作台跳入，code 换 session
          const { data } = await authApi.exchangeCode(code)
          setUser(data.user)
          // 清除 URL 中的 code 参数
          window.history.replaceState({}, '', window.location.pathname)
        } else {
          const { data } = await authApi.status()
          if (data.authenticated && data.user) setUser(data.user)
        }
      } catch {
        // 401 由 axios 拦截器处理，跳转到飞书登录
      } finally {
        setChecking(false)
      }
    }

    doCheck()
  }, [])

  if (checking) {
    return (
      <div style={{ display:'flex', alignItems:'center', justifyContent:'center', height:'100vh' }}>
        <Spin size="large" tip="正在验证身份..." />
      </div>
    )
  }

  return <Outlet />
}
