/** src/router.tsx — 集中路由定义 */
import { createBrowserRouter, Navigate } from 'react-router-dom'
import { AuthGuard } from './components/AuthGuard'
import { AppLayout } from './components/AppLayout'
import { ComboMatrix } from './pages/ComboMatrix'
import { ProgressLandscape } from './pages/ProgressLandscape'

export const router = createBrowserRouter([
  {
    // 鉴权守卫（最外层）
    element: <AuthGuard />,
    children: [
      {
        // 应用布局（侧边栏 + 内容区）
        element: <AppLayout />,
        children: [
          { path: '/', element: <Navigate to="/combo-matrix" replace /> },
          { path: '/combo-matrix', element: <ComboMatrix /> },
          { path: '/progress', element: <ProgressLandscape /> },
        ],
      },
    ],
  },
])
