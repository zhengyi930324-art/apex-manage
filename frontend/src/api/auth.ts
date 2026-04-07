/** src/api/auth.ts — 鉴权相关接口 */
import client from './client'

export interface User {
  open_id: string
  name: string
  avatar: string
  en_name?: string
}

export const authApi = {
  /** 获取当前登录状态 */
  status: () =>
    client.get<{ authenticated: boolean; user?: User }>('/auth/status'),

  /** 飞书工作台 code 换 session（POST） */
  exchangeCode: (code: string) =>
    client.post<{ user: User }>('/auth/feishu/callback', { code }),

  /** 登出 */
  logout: () => client.get('/auth/logout'),
}
