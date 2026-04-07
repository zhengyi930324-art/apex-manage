import { memo, type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import type { TableColumnsType } from 'antd'
import {
  Button,
  Card,
  Empty,
  message,
  Popover,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Tooltip,
  TreeSelect,
  Typography,
} from 'antd'
import {
  FileExcelOutlined,
  ReloadOutlined,
  SearchOutlined,
} from '@ant-design/icons'
import { comboApi, type CellItem, type TargetHighlightItem } from '../../api/combo'
import { useElementHeight } from '../../hooks/useElementHeight'
import { downloadBlobResponse } from '../../utils/download'

type MatrixQueryParams = {
  indication: string[]
  stage: string[]
  hideNoCombo: boolean
}

type MatrixRow = {
  key: string
  target: string
}

type ComboPersistedState = {
  draftDiseases: string[]
  draftStageLabels: string[]
  hideNoCombo: boolean
  queryParams: MatrixQueryParams | null
}

const LEGEND_ITEMS = [
  { label: 'III期临床 / 申请上市 / 批准上市', color: 'success' as const },
  { label: 'II期临床 / II-III期临床', color: 'warning' as const },
  { label: 'I期临床 / I-II期临床', color: 'default' as const },
  { label: '临床前 / 申报临床', color: 'error' as const },
]

const PHASE_SCORE_LEGEND = [
  { score: '4.0', label: 'Approved(批准上市)', color: '#1d4ed8' },
  { score: '3.5', label: 'BLA(申请上市)', color: '#2563eb' },
  { score: '3.0', label: 'Phase III(III期临床)', color: '#3b82f6' },
  { score: '2.5', label: 'Phase II/III(II/III期临床)', color: '#60a5fa' },
  { score: '2.0', label: 'Phase II(II期临床)', color: '#93bbfd' },
  { score: '1.5', label: 'Phase I/II(I/II期临床)', color: '#a8b8d8' },
  { score: '1.0', label: 'Phase I(I期临床)', color: '#94a3b8' },
  { score: '0.5', label: 'IND(申报临床)', color: '#cbd5e1' },
  { score: '0.1', label: 'PreClinical(临床前)', color: '#e2e8f0' },
]
const MATRIX_HEADER_HEIGHT = 100
const SCORE_COLOR_MAP: Record<string, string> = PHASE_SCORE_LEGEND.reduce<Record<string, string>>((map, item) => {
  map[item.score] = item.color
  return map
}, {})
const STAGE_BADGE_LABEL_MAP: Record<string, string> = {
  approved: 'Approved',
  application: 'BLA',
  phase3: 'Phase III',
  phase23: 'Phase II/III',
  phase2: 'Phase II',
  phase12: 'Phase I/II',
  phase1: 'Phase I',
  ind: 'IND',
  preclinical: 'PreClinical',
}

function ComboMatrixSkeleton() {
  const columnCount = 6
  const rowCount = 5

  return (
    <div className="table-skeleton table-skeleton--combo" aria-hidden="true">
      <div className="table-skeleton__row table-skeleton__row--header">
        <div className="table-skeleton__cell table-skeleton__cell--wide">
          <div className="table-skeleton__bar table-skeleton__bar--title" />
        </div>
        <div className="table-skeleton__cell">
          <div className="table-skeleton__bar table-skeleton__bar--value" />
        </div>
        {Array.from({ length: columnCount }).map((_, index) => (
          <div key={`header-${index}`} className="table-skeleton__cell">
            <div className="table-skeleton__bar table-skeleton__bar--value" />
          </div>
        ))}
      </div>

      {Array.from({ length: rowCount }).map((_, rowIndex) => (
        <div key={`row-${rowIndex}`} className="table-skeleton__row">
          <div className="table-skeleton__cell table-skeleton__cell--wide">
            <div className="table-skeleton__bar table-skeleton__bar--title" />
          </div>
          <div className="table-skeleton__cell">
            <div className="table-skeleton__bar table-skeleton__bar--score" />
          </div>
          {Array.from({ length: columnCount }).map((__, colIndex) => (
            <div key={`cell-${rowIndex}-${colIndex}`} className="table-skeleton__cell">
              <div className="table-skeleton__bar table-skeleton__bar--score" />
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

function getStageFilterLabel(stageKey: string, fallbackLabel: string) {
  return STAGE_BADGE_LABEL_MAP[stageKey] ?? fallbackLabel
}

let comboPersistedState: ComboPersistedState | null = null

function normalizeQueryValues(value?: string[] | string | null) {
  if (Array.isArray(value)) {
    return value.filter(Boolean)
  }
  if (!value) {
    return []
  }
  return value.split(',').map((item) => item.trim()).filter(Boolean)
}

function isSameQueryValues(left: string[], right: string[]) {
  return left.length === right.length && left.every((item, index) => item === right[index])
}

function buildMatrixQueryParams(
  diseases: string[],
  allDiseases: string[],
  stageLabels: string[],
  allStageLabels: string[],
  stageGroups: Map<string, string[]>,
  hideNoCombo: boolean,
): MatrixQueryParams {
  const nextDiseases = diseases.length ? diseases : allDiseases
  const nextStageLabels = stageLabels.length ? stageLabels : allStageLabels

  return {
    indication: nextDiseases,
    stage: buildStageKeys(nextStageLabels, stageGroups),
    hideNoCombo,
  }
}

function loadComboPersistedState(): ComboPersistedState | null {
  return comboPersistedState
}

function saveComboPersistedState(state: ComboPersistedState) {
  comboPersistedState = state
}

function buildStageKeys(stageLabels: string[], stageGroups: Map<string, string[]>) {
  return stageLabels.flatMap((label) => stageGroups.get(label) ?? [])
}

function buildCellMap(cells: CellItem[]) {
  const map = new Map<string, CellItem[]>()

  cells.forEach((cell) => {
    const keyAB = `${cell.target_a}|${cell.target_b}`
    const keyBA = `${cell.target_b}|${cell.target_a}`
    const itemsAB = map.get(keyAB)
    const itemsBA = map.get(keyBA)

    if (itemsAB) {
      itemsAB.push(cell)
    } else {
      map.set(keyAB, [cell])
    }

    if (itemsBA) {
      itemsBA.push(cell)
    } else {
      map.set(keyBA, [cell])
    }
  })

  // 每个靶点对的药品按分值降序
  map.forEach((items, key) => {
    map.set(key, items.sort((a, b) => b.score - a.score))
  })

  return map
}

function buildTargetHighestScoreMap(cells: CellItem[]) {
  const map = new Map<string, number>()

  cells.forEach((cell) => {
    const targetAScore = map.get(cell.target_a) ?? -1
    const targetBScore = map.get(cell.target_b) ?? -1

    if (cell.score > targetAScore) {
      map.set(cell.target_a, cell.score)
    }

    if (cell.score > targetBScore) {
      map.set(cell.target_b, cell.score)
    }
  })

  return map
}

function buildTargetHighlightMap(items: TargetHighlightItem[]) {
  return new Map(items.map((item) => [item.target, item]))
}

function buildDiseaseTreeData(indications: Record<string, string[]>) {
  return Object.entries(indications).map(([area, diseases]) => ({
    value: `ta:${area}`,
    title: area,
    selectable: false,
    children: diseases.map((disease) => ({
      value: disease,
      title: disease,
    })),
  }))
}

function renderCenteredTitle(title: ReactNode) {
  return <span style={{ display: 'block', textAlign: 'center' }}>{title}</span>
}

function getStageBadgeLabel(stageKey: string) {
  return STAGE_BADGE_LABEL_MAP[stageKey] ?? stageKey
}

function ComboDrugCard({
  title,
  subtitle,
  stageKey,
  originator,
  allInstitutions,
  highestStageDate,
  nctId,
  footerTag,
}: {
  title: string
  subtitle?: string
  stageKey: string
  originator: string
  allInstitutions: string
  highestStageDate: string
  nctId: string
  footerTag: string
}) {
  return (
    <div className="combo-hover-card__drug">
      <div className="combo-hover-card__drug-head">
        <div className="combo-hover-card__drug-titles">
          <div className="combo-hover-card__drug-title">{title || '--'}</div>
          {subtitle ? <div className="combo-hover-card__drug-subtitle">{subtitle}</div> : null}
        </div>
        <span className="combo-hover-card__phase-badge">{getStageBadgeLabel(stageKey)}</span>
      </div>

      <div className="combo-hover-card__content">
        <div className="combo-hover-card__row">
          <span>药品英文名:</span>
          <strong>{subtitle || title || '--'}</strong>
        </div>
        <div className="combo-hover-card__row">
          <span>原研机构:</span>
          <strong>{originator || '--'}</strong>
        </div>
        <div className="combo-hover-card__row">
          <span>所有研究机构:</span>
          <strong>{allInstitutions || '--'}</strong>
        </div>
        <div className="combo-hover-card__row">
          <span>最高阶段日期:</span>
          <strong>{highestStageDate || '--'}</strong>
        </div>
        <div className="combo-hover-card__row">
          <span>nctId:</span>
          <strong>{nctId || '--'}</strong>
        </div>
      </div>

      <div className="combo-hover-card__footer">
        <span className="combo-hover-card__pill">{footerTag}</span>
      </div>
    </div>
  )
}

const DrugDetailList = memo(function DrugDetailList({ cells }: { cells: CellItem[] }) {
  const topCell = cells[0]
  const comboLabel = topCell ? `${topCell.target_a} + ${topCell.target_b} 组合` : '组合详情'

  return (
    <div className="combo-hover-card">
      <div className="combo-hover-card__header">
        <div className="combo-hover-card__header-title">{comboLabel}</div>
        <span className="combo-hover-card__count-badge">{cells.length} 个药品</span>
      </div>
      <div className="combo-hover-card__divider" />
      <div className="combo-hover-card__scroll">
        {cells.map((cell, index) => (
          <ComboDrugCard
            key={`${cell.drug_name}-${cell.nct_id}-${index}`}
            title={cell.drug_name_cn || cell.drug_name || '--'}
            subtitle={cell.drug_name}
            stageKey={cell.stage_key}
            originator={cell.originator}
            allInstitutions={cell.all_institutions}
            highestStageDate={cell.highest_stage_date}
            nctId={cell.nct_id}
            footerTag="组合药物"
          />
        ))}
      </div>
    </div>
  )
})

const MatrixScore = memo(function MatrixScore({ cells }: { cells?: CellItem[] }) {
  if (!cells?.length) {
    return <Tag bordered={false}>-</Tag>
  }

  const top = cells[0]
  const scoreText = top.score.toFixed(1)
  const backgroundColor = SCORE_COLOR_MAP[scoreText] ?? '#64748b'

  return (
    <Popover
      trigger="hover"
      placement="right"
      destroyOnHidden
      overlayClassName="combo-detail-popover"
      content={() => <DrugDetailList cells={cells} />}
    >
      <Tag
        bordered={false}
        style={{
          cursor: 'pointer',
          minWidth: 36,
          textAlign: 'center',
          backgroundColor,
          color: '#fff',
        }}
      >
        {scoreText}
      </Tag>
    </Popover>
  )
})

const TargetHighlightDetailList = memo(function TargetHighlightDetailList({
  highlight,
}: {
  highlight: TargetHighlightItem
}) {
  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      {highlight.drugs.map((drug, index) => (
        <ComboDrugCard
          key={`${drug.drug_name}-${drug.nct_id}-${index}`}
          title={drug.drug_name_cn || drug.drug_name || '--'}
          subtitle={drug.drug_name}
          stageKey={drug.stage_key}
          originator={drug.originator}
          allInstitutions={drug.all_institutions}
          highestStageDate={drug.highest_stage_date}
          nctId={drug.nct_id}
          footerTag="单靶点药物"
        />
      ))}
    </Space>
  )
})

const MatrixHighestPhase = memo(function MatrixHighestPhase({
  target,
  score,
  highlight,
}: {
  target: string
  score?: number
  highlight?: TargetHighlightItem
}) {
  const effectiveScore = highlight ? Math.max(score ?? -1, highlight.score) : score

  if (effectiveScore == null || effectiveScore < 0) {
    return <span>--</span>
  }

  const scoreText = effectiveScore.toFixed(1)
  if (!highlight) {
    return <span>{scoreText}</span>
  }

  const backgroundColor = SCORE_COLOR_MAP[scoreText] ?? '#64748b'

  return (
    <Popover
      trigger="hover"
      placement="right"
      destroyOnHidden
      overlayClassName="combo-detail-popover"
      content={() => (
        <div className="combo-hover-card">
          <div className="combo-hover-card__header">
            <div className="combo-hover-card__header-title">{highlight.target} 单靶点药物</div>
            <span className="combo-hover-card__count-badge">{highlight.drugs.length} 个药品</span>
          </div>
          <div className="combo-hover-card__divider" />
          <div className="combo-hover-card__scroll">
            <TargetHighlightDetailList highlight={highlight} />
          </div>
        </div>
      )}
    >
      <Tag
        bordered={false}
        style={{
          cursor: 'pointer',
          minWidth: 36,
          textAlign: 'center',
          backgroundColor,
          color: '#fff',
        }}
      >
        {scoreText}
      </Tag>
    </Popover>
  )
})

export function ComboMatrix() {
  const [messageApi, contextHolder] = message.useMessage()
  const { data: filtersData } = useQuery({
    queryKey: ['combo-filters'],
    staleTime: 0,
    refetchOnMount: 'always',
    queryFn: () => comboApi.getFilters().then((response) => response.data),
  })

  const [draftDiseases, setDraftDiseases] = useState<string[]>([])
  const [draftStageLabels, setDraftStageLabels] = useState<string[]>([])
  const [hideNoCombo, setHideNoCombo] = useState(false)
  const [queryParams, setQueryParams] = useState<MatrixQueryParams | null>(null)
  const [queryVersion, setQueryVersion] = useState(0)
  const [exporting, setExporting] = useState(false)
  const persistedStateRef = useRef<ComboPersistedState | null>(loadComboPersistedState())
  const hydratedStateRef = useRef(false)

  const indications = filtersData?.indications ?? {}
  const diseaseTreeData = useMemo(
    () => buildDiseaseTreeData(indications),
    [indications],
  )
  const allDiseases = useMemo(
    () => Object.values(indications).flat(),
    [indications],
  )

  const stageGroups = useMemo(() => {
    const groups = new Map<string, string[]>()

    ;(filtersData?.stages ?? []).forEach((stage) => {
      const stageLabel = getStageFilterLabel(stage.key, stage.label)
      groups.set(stageLabel, [...(groups.get(stageLabel) ?? []), stage.key])
    })

    return groups
  }, [filtersData])
  const stageScoreMap = useMemo(() => {
    const map = new Map<string, number[]>()
    ;(filtersData?.stages ?? []).forEach((stage) => {
      const stageLabel = getStageFilterLabel(stage.key, stage.label)
      map.set(stageLabel, [...(map.get(stageLabel) ?? []), stage.score])
    })
    return map
  }, [filtersData])
  const stageOptions = useMemo(
    () => Array.from(stageGroups.keys()).map((label) => {
      const scores = stageScoreMap.get(label) ?? []
      const scoreText = scores.length === 1
        ? scores[0].toFixed(1)
        : `${Math.min(...scores).toFixed(1)}~${Math.max(...scores).toFixed(1)}`
      return { label: `${label}（${scoreText}）`, value: label }
    }),
    [stageGroups, stageScoreMap],
  )
  const allStageLabels = useMemo(
    () => Array.from(stageGroups.keys()),
    [stageGroups],
  )
  const allStageKeys = useMemo(
    () => Array.from(stageGroups.values()).flat(),
    [stageGroups],
  )

  useEffect(() => {
    if (!filtersData || hydratedStateRef.current) return

    const persistedState = persistedStateRef.current
    const persistedDiseases = (persistedState?.draftDiseases ?? []).filter((item) => allDiseases.includes(item))
    const persistedStageLabels = (persistedState?.draftStageLabels ?? []).filter((item) => allStageLabels.includes(item))
    const nextDiseases = persistedDiseases.length ? persistedDiseases : allDiseases
    const nextStageLabels = persistedStageLabels.length ? persistedStageLabels : allStageLabels
    const nextHideNoCombo = persistedState?.hideNoCombo ?? false

    const persistedQueryDiseases = normalizeQueryValues(persistedState?.queryParams?.indication)
      .filter((item) => allDiseases.includes(item))
    const persistedQueryStageKeys = normalizeQueryValues(persistedState?.queryParams?.stage)
      .filter((item) => allStageKeys.includes(item))

    setDraftDiseases(nextDiseases)
    setDraftStageLabels(nextStageLabels)
    setHideNoCombo(nextHideNoCombo)
    setQueryParams({
      indication: persistedQueryDiseases.length ? persistedQueryDiseases : nextDiseases,
      stage: persistedQueryStageKeys.length ? persistedQueryStageKeys : buildStageKeys(nextStageLabels, stageGroups),
      hideNoCombo: persistedState?.queryParams?.hideNoCombo ?? nextHideNoCombo,
    })
    hydratedStateRef.current = true
  }, [allDiseases, allStageKeys, allStageLabels, filtersData, stageGroups])

  useEffect(() => {
    if (!hydratedStateRef.current) return

    saveComboPersistedState({
      draftDiseases,
      draftStageLabels,
      hideNoCombo,
      queryParams,
    })
  }, [draftDiseases, draftStageLabels, hideNoCombo, queryParams])

  useEffect(() => {
    if (!hydratedStateRef.current || !allDiseases.length || !allStageLabels.length) return

    const nextQueryParams = buildMatrixQueryParams(
      draftDiseases,
      allDiseases,
      draftStageLabels,
      allStageLabels,
      stageGroups,
      hideNoCombo,
    )

    const timer = window.setTimeout(() => {
      setQueryParams((current) => {
        if (
          isSameQueryValues(current?.indication ?? [], nextQueryParams.indication) &&
          isSameQueryValues(current?.stage ?? [], nextQueryParams.stage) &&
          current?.hideNoCombo === nextQueryParams.hideNoCombo
        ) {
          return current
        }
        return nextQueryParams
      })
    }, 250)

    return () => window.clearTimeout(timer)
  }, [allDiseases, allStageLabels, draftDiseases, draftStageLabels, hideNoCombo, stageGroups])

  const { data: matrixData, isFetching } = useQuery({
    queryKey: ['combo-matrix', queryParams, queryVersion],
    enabled: Boolean(queryParams),
    staleTime: 0,
    refetchOnMount: 'always',
    queryFn: () => comboApi.getMatrix(queryParams!).then((response) => response.data),
  })

  const targets = matrixData?.targets ?? []
  const targetLabels = useMemo(
    () => targets.map((item) => item.label),
    [targets],
  )
  const cells = matrixData?.cells ?? []
  const targetHighlights = matrixData?.target_highlights ?? []
  const cellMap = useMemo(() => buildCellMap(cells), [cells])
  const targetHighestScoreMap = useMemo(
    () => buildTargetHighestScoreMap(cells),
    [cells],
  )
  const targetHighlightMap = useMemo(
    () => buildTargetHighlightMap(targetHighlights),
    [targetHighlights],
  )

  const dataSource = useMemo<MatrixRow[]>(
    () => targetLabels.map((target) => ({ key: target, target })),
    [targetLabels],
  )

  const columns = useMemo<TableColumnsType<MatrixRow>>(() => {
    const targetHighestScore = (t: string) => {
      const s = targetHighestScoreMap.get(t)
      return (
        <MatrixHighestPhase
          target={t}
          score={s}
          highlight={targetHighlightMap.get(t)}
        />
      )
    }

    const baseColumns: TableColumnsType<MatrixRow> = [
      {
        title: renderCenteredTitle('靶点'),
        key: 'target',
        fixed: 'left',
        width: 160,
        children: [
          {
            title: renderCenteredTitle('最高阶段'),
            dataIndex: 'target',
            key: 'target',
            fixed: 'left',
            width: 160,
            align: 'center',
          },
        ],
      },
      {
        title: renderCenteredTitle('最高阶段'),
        key: 'highestPhase',
        fixed: 'left',
        width: 140,
        children: [
          {
            title: renderCenteredTitle('-'),
            key: 'highestPhase',
            fixed: 'left',
            width: 140,
            align: 'center',
            render: (_, record) => targetHighestScore(record.target),
          },
        ],
      },
    ]

    const matrixColumns: TableColumnsType<MatrixRow> = targetLabels.map((columnTarget) => ({
      title: renderCenteredTitle(columnTarget),
      key: columnTarget,
      children: [
        {
          title: renderCenteredTitle(
            <MatrixHighestPhase
              target={columnTarget}
              score={targetHighestScoreMap.get(columnTarget)}
              highlight={targetHighlightMap.get(columnTarget)}
            />,
          ),
          key: `${columnTarget}-phase`,
          width: 110,
          align: 'center' as const,
          render: (_: unknown, record: MatrixRow) => {
            if (record.target === columnTarget) return <Tag bordered={false}>-</Tag>
            return <MatrixScore cells={cellMap.get(`${record.target}|${columnTarget}`)} />
          },
        },
      ],
    }))

    return [...baseColumns, ...matrixColumns]
  }, [cellMap, targetHighlightMap, targetHighestScoreMap, targetLabels])

  const { ref: measuredTableShellRef, height: tableShellHeight } = useElementHeight<HTMLDivElement>()
  const tableShellNodeRef = useRef<HTMLDivElement | null>(null)
  const [tableHeaderHeight, setTableHeaderHeight] = useState(MATRIX_HEADER_HEIGHT)

  const tableShellRef = useCallback((node: HTMLDivElement | null) => {
    tableShellNodeRef.current = node
    measuredTableShellRef(node)
  }, [measuredTableShellRef])

  useEffect(() => {
    const shellNode = tableShellNodeRef.current
    if (!shellNode) {
      setTableHeaderHeight(MATRIX_HEADER_HEIGHT)
      return
    }

    const updateHeaderHeight = () => {
      const headerNode = shellNode.querySelector('.ant-table-header') as HTMLElement | null
      setTableHeaderHeight(headerNode?.clientHeight ?? MATRIX_HEADER_HEIGHT)
    }

    updateHeaderHeight()

    const headerNode = shellNode.querySelector('.ant-table-header') as HTMLElement | null
    if (!headerNode) {
      return
    }

    const observer = new ResizeObserver(updateHeaderHeight)
    observer.observe(headerNode)
    window.addEventListener('resize', updateHeaderHeight)

    return () => {
      observer.disconnect()
      window.removeEventListener('resize', updateHeaderHeight)
    }
  }, [columns, targets.length])

  const matrixScrollY = tableShellHeight > 0
    ? Math.max(tableShellHeight - tableHeaderHeight, 140)
    : 208

  const handleHideNoComboChange = (checked: boolean) => {
    setHideNoCombo(checked)
    setQueryParams(
      buildMatrixQueryParams(
        draftDiseases,
        allDiseases,
        draftStageLabels,
        allStageLabels,
        stageGroups,
        checked,
      ),
    )
    setQueryVersion((current) => current + 1)
  }

  const handleQuery = () => {
    setQueryParams(
      buildMatrixQueryParams(
        draftDiseases,
        allDiseases,
        draftStageLabels,
        allStageLabels,
        stageGroups,
        hideNoCombo,
      ),
    )
    setQueryVersion((current) => current + 1)
  }

  const handleReset = () => {
    setDraftDiseases(allDiseases)
    setDraftStageLabels(allStageLabels)
    setHideNoCombo(false)
    setQueryParams(
      buildMatrixQueryParams(
        allDiseases,
        allDiseases,
        allStageLabels,
        allStageLabels,
        stageGroups,
        false,
      ),
    )
  }

  const handleExport = async () => {
    if (!queryParams) return

    try {
      setExporting(true)
      const response = await comboApi.exportMatrix({
        indication: queryParams.indication,
        stage: queryParams.stage,
      })
      downloadBlobResponse(response, `Apex靶点分析_${Date.now()}.xlsx`)
      messageApi.success('Excel 导出成功')
    } catch {
      messageApi.error('Excel 导出失败，请稍后重试')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="app-content combo-page">
      {contextHolder}

      <Card className="panel combo-filter-card" styles={{ body: { padding: 16 } }}>
        <Space direction="vertical" size={16} style={{ width: '100%' }}>
          <Space wrap size={24} align="end" style={{ width: '100%' }}>
            <Space direction="vertical" size={6}>
              <Typography.Text type="secondary">疾病</Typography.Text>
              <TreeSelect
                treeCheckable
                allowClear
                showSearch
                treeDefaultExpandAll
                placeholder="默认全部疾病"
                style={{ minWidth: 320 }}
                popupMatchSelectWidth={420}
                popupClassName="disease-tree-dropdown"
                maxTagCount="responsive"
                value={draftDiseases}
                treeData={diseaseTreeData}
                treeNodeFilterProp="title"
                treeTitleRender={(node) => (
                  <Tooltip title={node.title as string} mouseEnterDelay={0.5}>
                    <span>{node.title as string}</span>
                  </Tooltip>
                )}
                onChange={setDraftDiseases}
                dropdownRender={(menu) => (
                  <>
                    <div style={{ padding: '4px 12px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                        {draftDiseases.length ? `已选 ${draftDiseases.length} / ${allDiseases.length}` : `共 ${allDiseases.length} 个疾病`}
                      </Typography.Text>
                      <Button
                        type="link"
                        size="small"
                        onClick={() => setDraftDiseases(draftDiseases.length === allDiseases.length ? [] : allDiseases)}
                      >
                        {draftDiseases.length === allDiseases.length ? '取消全选' : '全选'}
                      </Button>
                    </div>
                    {menu}
                  </>
                )}
              />
            </Space>

            <Space direction="vertical" size={6}>
              <Typography.Text type="secondary">研发阶段</Typography.Text>
              <Select
                mode="multiple"
                allowClear
                placeholder="默认全部阶段"
                style={{ minWidth: 280 }}
                value={draftStageLabels}
                options={stageOptions}
                maxTagCount="responsive"
                onChange={(values) => setDraftStageLabels(values)}
                dropdownRender={(menu) => (
                  <>
                    <div style={{ padding: '4px 12px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                        {draftStageLabels.length ? `已选 ${draftStageLabels.length} / ${allStageLabels.length}` : `共 ${allStageLabels.length} 个阶段`}
                      </Typography.Text>
                      <Button
                        type="link"
                        size="small"
                        onClick={() => setDraftStageLabels(draftStageLabels.length === allStageLabels.length ? [] : allStageLabels)}
                      >
                        {draftStageLabels.length === allStageLabels.length ? '取消全选' : '全选'}
                      </Button>
                    </div>
                    {menu}
                  </>
                )}
              />
            </Space>

            <Space style={{ marginBottom: 4 }}>
              <Switch checked={hideNoCombo} onChange={handleHideNoComboChange} />
              <Typography.Text>隐藏无组合靶点</Typography.Text>
            </Space>

            <Space style={{ marginLeft: 'auto' }}>
              <Button type="primary" icon={<SearchOutlined />} onClick={handleQuery}>
                查询
              </Button>
              <Button icon={<ReloadOutlined />} onClick={handleReset}>
                重置
              </Button>
              <Button
                icon={<FileExcelOutlined />}
                onClick={handleExport}
                loading={exporting}
                disabled={!queryParams || !matrixData?.cells.length}
              >
                导出 Excel
              </Button>
            </Space>
          </Space>

          {/* <Space wrap>
            <Tag color="blue">{draftDiseases.length ? `${draftDiseases.length} 个疾病` : '默认全部疾病'}</Tag>
            <Tag>{draftStageLabels.length ? `${draftStageLabels.length} 个阶段` : '默认全部阶段'}</Tag>
            <Tag>{hideNoCombo ? '隐藏无组合靶点' : '保留空白行列'}</Tag>
          </Space> */}
        </Space>
      </Card>

      <Card
        className="panel combo-result-card"
        styles={{
          body: {
            paddingBottom:0
          }
        }}
      >
        <Typography.Paragraph type="secondary" style={{ marginTop: 0 }}>
          {matrixData
            ? `当前展示 ${targets.length} 个靶点，覆盖 ${matrixData.cells.length} 个组合单元，共 ${matrixData.total_targets} 个靶点。`
            : '按照疾病和阶段条件查看双靶点组合矩阵。'}
        </Typography.Paragraph>

        {isFetching && !matrixData ? (
          <ComboMatrixSkeleton />
        ) : !targets.length ? (
          <Table
            bordered
            pagination={false}
            className="matrix-ant-table matrix-ant-table--empty"
            dataSource={[{ key: 'highestPhase', target: '最高阶段' }]}
            columns={[
              { title: '靶点', dataIndex: 'target', key: 'target', width: 160 },
              {
                title: '最高阶段',
                key: 'highestPhase',
                width: 140,
                align: 'center',
                render: () => <Tag bordered={false}>-</Tag>,
              },
            ]}
          />
        ) : (
          <>
            <div ref={tableShellRef} className="table-scroll-shell">
              <Table<MatrixRow>
                rowKey="key"
                virtual
                sticky
                bordered
                pagination={false}
                className="matrix-ant-table"
                columns={columns}
                dataSource={dataSource}
                scroll={{
                  x: 320 + targets.length * 110,
                  y: matrixScrollY,
                }}
              />
            </div>

            <div style={{ padding: '12px 0 0', display: 'flex', flexWrap: 'wrap', gap: '6px 16px', alignItems: 'center' }}>
              <Typography.Text strong style={{ fontSize: 12 }}>阶段分值说明：</Typography.Text>
              {PHASE_SCORE_LEGEND.map((item) => (
                <Space key={item.score} size={4}>
                  <span style={{ display: 'inline-block', width: 10, height: 10, borderRadius: '50%', background: item.color }} />
                  <Typography.Text style={{ fontSize: 12 }}>{item.score}: {item.label}</Typography.Text>
                </Space>
              ))}
            </div>
          </>
        )}
      </Card>
    </div>
  )
}
