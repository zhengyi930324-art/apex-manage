/** src/api/combo.ts — 组合矩阵相关接口 */
import client from './client'
import { repeatArrayParamsSerializer } from './query'

export interface TargetItem { key: string; label: string }

export interface CellItem {
  target_a: string
  target_b: string
  indication: string
  ta: string
  stage_key: string
  status: string
  score: number
  drug_name_cn: string
  drug_name: string
  originator: string
  all_institutions: string
  nct_id: string
  highest_stage_date: string
}

export interface TargetHighlightDrugItem {
  drug_name_cn: string
  drug_name: string
  stage_key: string
  originator: string
  all_institutions: string
  nct_id: string
  highest_stage_date: string
  score: number
}

export interface TargetHighlightItem {
  target: string
  score: number
  drugs: TargetHighlightDrugItem[]
}

export interface MatrixData {
  targets: TargetItem[]
  cells: CellItem[]
  target_highlights: TargetHighlightItem[]
  total_targets: number
}

export interface FiltersData {
  treatment_areas: string[]
  indications: Record<string, string[]>
  stages: { key: string; label: string; status: string; score: number }[]
}

export const comboApi = {
  getMatrix: (params: {
    ta?: string[]
    indication?: string[]
    stage?: string[]
    hideNoCombo?: boolean
  }) => client.get<MatrixData>('/api/v1/combo/matrix', {
    params,
    paramsSerializer: repeatArrayParamsSerializer,
  }),

  exportMatrix: (params: {
    ta?: string[]
    indication?: string[]
    stage?: string[]
  }) => client.get<Blob>('/api/v1/combo/export', {
    params,
    paramsSerializer: repeatArrayParamsSerializer,
    responseType: 'blob',
  }),

  getFilters: () => client.get<FiltersData>('/api/v1/combo/filters'),
}
