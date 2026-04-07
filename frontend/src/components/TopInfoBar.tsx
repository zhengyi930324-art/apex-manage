import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Avatar, Space, Tooltip, Typography } from 'antd'
import { LogoutOutlined } from '@ant-design/icons'
import { systemApi } from '../api/system'
import { useAuthStore } from '../stores/useAuthStore'

function formatSyncTime(value: string | null | undefined) {
  if (!value) return '--'

  const normalizedValue = value.includes(' ') && !value.includes('T')
    ? value.replace(' ', 'T')
    : value
  const date = new Date(normalizedValue)
  if (Number.isNaN(date.getTime())) return value

  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date).replace(/\//g, '-')
}

export function TopInfoBar() {
  const user = useAuthStore((state) => state.user)
  const { data } = useQuery({
    queryKey: ['system-status'],
    queryFn: () => systemApi.getStatus().then((response) => response.data),
  })

  const primaryName = user?.name || user?.en_name || 'Apex Analyst'
  const secondaryName = useMemo(() => {
    if (user?.en_name && user.en_name !== user.name) return user.en_name
    return null
  }, [user?.en_name, user?.name])

  const handleLogout = () => {
    window.location.href = '/auth/logout'
  }

  return (
    <div className="top-info-bar">
      <div className="top-info-bar__brand">
        <div className="top-info-bar__logo" aria-hidden="true">
          <span>A</span>
          <span>√</span>
        </div>
        <Space size={14} align="center">
          <Typography.Title level={4} className="top-info-bar__title">
            Apex 早期靶点情报分析智能体
          </Typography.Title>
          <span className="top-info-bar__badge">内测版 v1.3</span>
        </Space>
      </div>

      <Space size={16} align="center" className="top-info-bar__actions">
        <div className="top-info-bar__meta">
          <Typography.Text type="secondary">数据更新至: {formatSyncTime(data?.latest_sync?.ci_update_time)}</Typography.Text>
        </div>
        <div className="top-info-bar__divider" />
        <Space size={10} align="center">
          <Avatar src={user?.avatar} size={34} className="top-info-bar__avatar">
          {primaryName[0] || 'A'}
          </Avatar>
          <div className="top-info-bar__user">
            <div className="top-info-bar__user-name">{primaryName}</div>
            {secondaryName ? (
              <div className="top-info-bar__user-subtitle">{secondaryName}</div>
            ) : null}
          </div>
        </Space>
        <Tooltip title="退出登录">
          <button type="button" className="top-info-bar__logout" onClick={handleLogout}>
            <LogoutOutlined />
          </button>
        </Tooltip>
      </Space>
    </div>
  )
}
