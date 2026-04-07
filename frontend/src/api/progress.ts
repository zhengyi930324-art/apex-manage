/** src/api/progress.ts — 研发进展相关接口 */
import client from './client'
import { repeatArrayParamsSerializer } from './query'

export interface DrugItem {
  disease: string
  drug_name: string
  drug_name_en: string
  moa: string
  originator: string
  all_institutions: string
  nct_id: string
  stage_key: string
  status: string
  score: number
  latest_phase_date: string
}

export interface LaneItem {
  target: string
  drug_total: number
  drugs: DrugItem[]
}

export interface ProgressData {
  lanes: LaneItem[]
  page: number
  page_size: number
  total: number
  total_pages: number
  total_drugs: number
}

export interface TargetOption {
  value: string
  label: string
  index: string
}

export interface ProgressOptionsData {
  diseases: string[]
  disease_groups: Record<string, string[]>
  targets: TargetOption[]
  index_letters: string[]
}

export const progressApi = {
  getLandscape: (params: {
    disease?: string
    ta?: string[]
    target?: string[]
    stage?: string[]
    page?: number
    page_size?: number
    limit?: number
  }) => client.get<ProgressData>('/api/v1/progress/landscape', {
    params,
    paramsSerializer: repeatArrayParamsSerializer,
  }),

  exportLandscape: (params: {
    disease?: string
    ta?: string[]
    target?: string[]
    stage?: string[]
  }) => client.get<Blob>('/api/v1/progress/export', {
    params,
    paramsSerializer: repeatArrayParamsSerializer,
    responseType: 'blob',
  }),

  getOptions: (params?: {
    disease?: string
  }) => client.get<ProgressOptionsData>('/api/v1/progress/options', { params }),
}
