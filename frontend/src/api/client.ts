/** src/api/client.ts — Axios 实例，统一处理 401 跳转 */
import axios from 'axios'

const client = axios.create({
  baseURL: '/',
  withCredentials: true,
  timeout: 15000,
})

client.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error.response?.status === 401) {
      // 未登录 → 跳转飞书 OAuth
      window.location.href = '/auth/feishu/login?redirect=' + encodeURIComponent(window.location.href)
    }
    return Promise.reject(error)
  },
)

export default client
