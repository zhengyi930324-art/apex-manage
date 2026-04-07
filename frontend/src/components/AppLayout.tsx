/** src/components/AppLayout.tsx — 应用主布局（Ant Design Sider + 内容区） */
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Layout,
  Menu,
} from 'antd'
import { TopInfoBar } from './TopInfoBar'

const { Sider, Content } = Layout

export function AppLayout() {
  const location = useLocation()
  const navigate = useNavigate()

  const selectedKey = location.pathname.startsWith('/progress') ? '/progress' : '/combo-matrix'

  return (
    <Layout className="app-shell">
      <TopInfoBar />

      <Layout className="app-body">
        <Sider
          width={256}
          theme="light"
          className="app-sider"
        >
          <Menu
            mode="inline"
            selectedKeys={[selectedKey]}
            className="app-sider__menu"
            items={[
              {
                key: '/combo-matrix',
                label: (
                  <div className="app-sider__menu-item">
                    <span>靶点组合竞争格局</span>
                  </div>
                ),
              },
              {
                key: '/progress',
                label: (
                  <div className="app-sider__menu-item">
                    <span>靶点研发进展格局</span>
                  </div>
                ),
              },
            ]}
            onClick={({ key }) => navigate(String(key))}
          />
        </Sider>

        <Layout>
          <Content className="app-main">
            <div className="app-outlet">
              <Outlet />
            </div>
          </Content>
        </Layout>
      </Layout>
    </Layout>
  )
}
