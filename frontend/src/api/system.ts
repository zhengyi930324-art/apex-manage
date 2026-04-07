import client from './client'

export interface SyncSummary {
  id: number
  trigger_source: string
  status: string
  started_at: string | null
  finished_at: string | null
  ci_update_time: string
  pipe_data_version: string
  combo_count: number
  progress_count: number
}

export interface RecentSyncRun {
  id: number
  trigger_source: string
  status: string
  started_at: string | null
  finished_at: string | null
  combo_count: number
  progress_count: number
  error_message: string
}

export interface SystemStatusData {
  latest_sync: SyncSummary | null
  next_run_at: string | null
  recent_runs: RecentSyncRun[]
}

export const systemApi = {
  getStatus: () => client.get<SystemStatusData>('/api/v1/system/status'),
}
