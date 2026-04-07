import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import type { TableColumnsType } from 'antd'
import {
  Button,
  Card,
  Checkbox,
  Empty,
  Input,
  message,
  Pagination,
  Popover,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
} from 'antd'
import {
  DownOutlined,
  FileExcelOutlined,
  ReloadOutlined,
  SearchOutlined,
} from '@ant-design/icons'
import { progressApi, type DrugItem, type TargetOption } from '../../api/progress'
import { useElementHeight } from '../../hooks/useElementHeight'
import { downloadBlobResponse } from '../../utils/download'

type StageColumn = {
  key: string
  label: string
  color: string
}

type ProgressQueryParams = {
  disease: string
  target: string[]
  page: number
  page_size: number
  limit: number
}

type ProgressCell = {
  stage: StageColumn
  drugs: DrugItem[]
}

type ProgressRow = {
  key: string
  target: string
  drugTotal: number
  cells: Record<string, ProgressCell>
}

type ProgressPersistedState = {
  draftDisease: string
  draftTargets: string[]
  activeIndex: string
  queryParams: ProgressQueryParams | null
}

const PAGE_SIZE = 20
const DRUG_LIMIT = 200
const INDEX_NAV_ITEMS = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ', '#']
const STAGE_COLUMNS: StageColumn[] = [
  { key: 'prec', label: 'PreClinical', color: 'red' },
  { key: 'ind', label: 'IND', color: 'red' },
  { key: 'phase1', label: 'Phase I', color: 'default' },
  { key: 'phase2', label: 'Phase II', color: 'gold' },
  { key: 'phase3', label: 'Phase III', color: 'green' },
  { key: 'bla', label: 'BLA', color: 'gold' },
  { key: 'market', label: 'Market', color: 'green' },
]
let progressPersistedState: ProgressPersistedState | null = null

function ProgressLandscapeSkeleton() {
  const visibleStages = STAGE_COLUMNS.slice(0, 5)

  return (
    <div className="table-skeleton table-skeleton--progress" aria-hidden="true">
      <div className="table-skeleton__row table-skeleton__row--header">
        <div className="table-skeleton__cell table-skeleton__cell--wide">
          <div className="table-skeleton__bar table-skeleton__bar--title" />
        </div>
        {visibleStages.map((stage) => (
          <div key={stage.key} className="table-skeleton__cell table-skeleton__cell--progress">
            <div className="table-skeleton__bar table-skeleton__bar--value" />
          </div>
        ))}
      </div>

      {Array.from({ length: 4 }).map((_, rowIndex) => (
        <div key={`lane-${rowIndex}`} className="table-skeleton__row">
          <div className="table-skeleton__cell table-skeleton__cell--wide">
            <div className="table-skeleton__bar table-skeleton__bar--title" />
            <div className="table-skeleton__bar table-skeleton__bar--meta" />
          </div>
          {visibleStages.map((stage, columnIndex) => (
            <div key={`${stage.key}-${rowIndex}-${columnIndex}`} className="table-skeleton__cell table-skeleton__cell--progress">
              {(rowIndex + columnIndex) % 2 === 0 ? (
                <div className="progress-card-skeleton">
                  <div className="table-skeleton__bar table-skeleton__bar--title" />
                  <div className="table-skeleton__bar table-skeleton__bar--meta" />
                  <div className="table-skeleton__bar table-skeleton__bar--meta" />
                  <div className="table-skeleton__bar table-skeleton__bar--meta" />
                </div>
              ) : (
                <div className="table-skeleton__bar table-skeleton__bar--score" />
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

function mapStageKeyToColumn(stageKey: string) {
  if (stageKey === 'approved') return 'market'
  if (stageKey === 'application') return 'bla'
  if (stageKey === 'phase3') return 'phase3'
  if (stageKey === 'phase23' || stageKey === 'phase2') return 'phase2'
  if (stageKey === 'phase12' || stageKey === 'phase1') return 'phase1'
  if (stageKey === 'ind') return 'ind'
  return 'prec'
}

function buildRows(lanes: { target: string; drug_total: number; drugs: DrugItem[] }[]): ProgressRow[] {
  return lanes.map((lane) => {
    const cells = Object.fromEntries(
      STAGE_COLUMNS.map((stage) => [
        stage.key,
        {
          stage,
          drugs: lane.drugs.filter((drug) => mapStageKeyToColumn(drug.stage_key) === stage.key),
        },
      ]),
    ) as Record<string, ProgressCell>

    return {
      key: lane.target,
      target: lane.target,
      drugTotal: lane.drug_total,
      cells,
    }
  })
}

function getDefaultIndex(indexLetters: string[]) {
  return indexLetters.find((item) => item !== '#') ?? indexLetters[0] ?? '#'
}

function getAllTargetValues(targets: TargetOption[]) {
  return targets.map((item) => item.value)
}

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

function loadProgressPersistedState(): ProgressPersistedState | null {
  return progressPersistedState
}

function saveProgressPersistedState(state: ProgressPersistedState) {
  progressPersistedState = state
}

function buildProgressQueryParams(
  disease: string,
  targets: string[],
  current: ProgressQueryParams | null,
): ProgressQueryParams {
  return {
    disease,
    target: targets,
    page: 1,
    page_size: current?.page_size ?? PAGE_SIZE,
    limit: current?.limit ?? DRUG_LIMIT,
  }
}

function buildDiseaseGroupOptions(
  diseaseGroups: Record<string, string[]>,
  diseases: string[],
) {
  const groupedOptions = Object.entries(diseaseGroups)
    .filter(([, groupDiseases]) => groupDiseases.length)
    .map(([treatmentArea, groupDiseases]) => ({
      label: treatmentArea,
      options: groupDiseases.map((disease) => ({
        label: disease,
        value: disease,
        title: disease,
      })),
    }))

  if (groupedOptions.length) {
    return groupedOptions
  }

  return [{
    label: '疾病',
    options: diseases.map((disease) => ({
      label: disease,
      value: disease,
      title: disease,
    })),
  }]
}

function getDefaultDisease(
  diseaseGroups: Record<string, string[]>,
  diseases: string[],
) {
  for (const groupDiseases of Object.values(diseaseGroups)) {
    if (groupDiseases.length) {
      return groupDiseases[0]
    }
  }

  return diseases[0] ?? ''
}

function buildTargetGroups(targets: TargetOption[]) {
  return INDEX_NAV_ITEMS.map((index) => ({
    index,
    items: targets.filter((item) => item.index === index),
  })).filter((group) => group.items.length)
}

type TargetSelectorProps = {
  open: boolean
  disabled: boolean
  options: TargetOption[]
  selectedTargets: string[]
  keyword: string
  activeIndex: string
  onOpenChange: (open: boolean) => void
  onKeywordChange: (value: string) => void
  onActiveIndexChange: (value: string) => void
  onToggleTarget: (value: string) => void
  onSelectAll: () => void
  onClearAll: () => void
}

const TargetSelector = memo(function TargetSelector({
  open,
  disabled,
  options,
  selectedTargets,
  keyword,
  activeIndex,
  onOpenChange,
  onKeywordChange,
  onActiveIndexChange,
  onToggleTarget,
  onSelectAll,
  onClearAll,
}: TargetSelectorProps) {
  const groupListRef = useRef<HTMLDivElement | null>(null)
  const groupRefs = useRef<Record<string, HTMLDivElement | null>>({})
  const selectedTargetSet = useMemo(() => new Set(selectedTargets), [selectedTargets])

  const filteredTargets = useMemo(() => {
    const normalizedKeyword = keyword.trim().toLowerCase()
    if (!normalizedKeyword) return options
    return options.filter((item) => item.label.toLowerCase().includes(normalizedKeyword))
  }, [keyword, options])

  const targetGroups = useMemo(
    () => buildTargetGroups(filteredTargets),
    [filteredTargets],
  )
  const availableIndexes = useMemo(
    () => targetGroups.map((group) => group.index),
    [targetGroups],
  )
  const availableIndexSet = useMemo(
    () => new Set(availableIndexes),
    [availableIndexes],
  )
  const allSelected = options.length > 0 && selectedTargets.length === options.length

  useEffect(() => {
    if (!targetGroups.length) return
    if (!availableIndexSet.has(activeIndex)) {
      onActiveIndexChange(targetGroups[0].index)
    }
  }, [activeIndex, availableIndexSet, onActiveIndexChange, targetGroups])

  const handleJumpToIndex = (index: string) => {
    if (!availableIndexSet.has(index)) return
    onActiveIndexChange(index)

    const container = groupListRef.current
    const groupNode = groupRefs.current[index]
    if (!container || !groupNode) return

    container.scrollTo({
      top: groupNode.offsetTop - container.offsetTop,
      behavior: 'smooth',
    })
  }

  return (
    <Popover
      trigger="click"
      placement="bottomLeft"
      open={open}
      destroyOnHidden
      onOpenChange={onOpenChange}
      content={(
        <div className="progress-target-panel">
          <div className="progress-target-panel__header">
            <div>
              <h2>靶点筛选</h2>
              <p>默认选中当前疾病下全部靶点，支持搜索、分组多选和 A-Z / # 快速定位。</p>
            </div>
          </div>

          <div className="progress-target-panel__toolbar">
            <Input
              allowClear
              placeholder="搜索靶点"
              value={keyword}
              onChange={(event) => onKeywordChange(event.target.value)}
            />
            <Space size={4}>
              <Button type="link" size="small" onClick={onSelectAll} disabled={!options.length || allSelected}>
                全选
              </Button>
              <Button type="link" size="small" onClick={onClearAll} disabled={!selectedTargets.length}>
                取消全选
              </Button>
            </Space>
          </div>

          <div className="progress-target-panel__summary">
            <Typography.Text type="secondary">
              已选 {selectedTargets.length} / {options.length}
            </Typography.Text>
          </div>

          <div className="progress-target-panel__body">
            <div className="progress-target-panel__nav">
              {availableIndexes.map((index) => (
                <button
                  key={index}
                  type="button"
                  className={`progress-index-chip${activeIndex === index ? ' is-active' : ''}`}
                  onClick={() => handleJumpToIndex(index)}
                >
                  {index}
                </button>
              ))}
            </div>

            <div ref={groupListRef} className="progress-target-panel__groups">
              {targetGroups.length ? targetGroups.map((group) => (
                <div
                  key={group.index}
                  ref={(node) => {
                    groupRefs.current[group.index] = node
                  }}
                  className="progress-target-group"
                >
                  <div className="progress-target-group__title">{group.index}</div>
                  <div className="progress-option-list">
                    {group.items.map((item) => (
                      <label key={item.value} className="progress-target-option">
                        <Checkbox
                          checked={selectedTargetSet.has(item.value)}
                          onChange={() => onToggleTarget(item.value)}
                        >
                          {item.label}
                        </Checkbox>
                      </label>
                    ))}
                  </div>
                </div>
              )) : (
                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="未找到匹配靶点" />
              )}
            </div>
          </div>
        </div>
      )}
    >
      <Button style={{ minWidth: 280, justifyContent: 'space-between' }} disabled={disabled}>
        <span>选择靶点</span>
        <Space size={8}>
          <Typography.Text>
            {selectedTargets.length ? `已选 ${selectedTargets.length} 个靶点` : '请选择靶点'}
          </Typography.Text>
          <DownOutlined />
        </Space>
      </Button>
    </Popover>
  )
})

const DrugCellCard = memo(function DrugCellCard({ drug }: { drug: DrugItem }) {
  const moaText = drug.moa || '--'

  return (
    <div className="progress-drug-card">
      <div className="progress-drug-card__title">{drug.drug_name_en || '--'}</div>
      <div className="progress-drug-card__meta">原研机构：{drug.originator || '--'}</div>
      <div className="progress-drug-card__meta">所有研究机构：{drug.all_institutions || '--'}</div>
      <div className="progress-drug-card__meta">最高阶段日期：{drug.latest_phase_date || '--'}</div>
      <div className="progress-drug-card__meta">nctId：{drug.nct_id || '--'}</div>
      <div className="progress-drug-card__moa">
        <Tooltip title={moaText}>
          <Tag color="blue" bordered={false} className="progress-drug-card__moa-tag">
            <span className="progress-drug-card__moa-text">
              {moaText}
            </span>
          </Tag>
        </Tooltip>
      </div>
    </div>
  )
})

export function ProgressLandscape() {
  const [messageApi, contextHolder] = message.useMessage()
  const { data: diseaseOptionsData } = useQuery({
    queryKey: ['progress-diseases'],
    staleTime: 0,
    refetchOnMount: 'always',
    queryFn: () => progressApi.getOptions().then((response) => response.data),
  })

  const [draftDisease, setDraftDisease] = useState('')
  const [draftTargets, setDraftTargets] = useState<string[]>([])
  const [targetKeyword, setTargetKeyword] = useState('')
  const [activeIndex, setActiveIndex] = useState<string>('#')
  const [targetPanelOpen, setTargetPanelOpen] = useState(false)
  const [pendingTargetSyncDisease, setPendingTargetSyncDisease] = useState<string | null>(null)
  const [pendingQuerySyncDisease, setPendingQuerySyncDisease] = useState<string | null>(null)
  const [queryParams, setQueryParams] = useState<ProgressQueryParams | null>(null)
  const [queryVersion, setQueryVersion] = useState(0)
  const [exporting, setExporting] = useState(false)
  const persistedStateRef = useRef<ProgressPersistedState | null>(loadProgressPersistedState())
  const skipRealtimeQueryRef = useRef(false)

  const { data: targetOptionsData } = useQuery({
    queryKey: ['progress-target-options', draftDisease],
    enabled: Boolean(draftDisease),
    staleTime: 0,
    refetchOnMount: 'always',
    queryFn: () => progressApi.getOptions({ disease: draftDisease }).then((response) => response.data),
  })

  const { data: progressData, isFetching } = useQuery({
    queryKey: ['progress-landscape', queryParams, queryVersion],
    enabled: Boolean(queryParams?.disease && queryParams?.target.length),
    staleTime: 0,
    refetchOnMount: 'always',
    queryFn: () => progressApi.getLandscape(queryParams!).then((response) => response.data),
  })

  const allTargetValues = useMemo(
    () => getAllTargetValues(targetOptionsData?.targets ?? []),
    [targetOptionsData?.targets],
  )
  const diseaseSelectOptions = useMemo(
    () => buildDiseaseGroupOptions(
      diseaseOptionsData?.disease_groups ?? {},
      diseaseOptionsData?.diseases ?? [],
    ),
    [diseaseOptionsData?.disease_groups, diseaseOptionsData?.diseases],
  )
  const defaultDisease = useMemo(
    () => getDefaultDisease(
      diseaseOptionsData?.disease_groups ?? {},
      diseaseOptionsData?.diseases ?? [],
    ),
    [diseaseOptionsData?.disease_groups, diseaseOptionsData?.diseases],
  )

  useEffect(() => {
    if (!defaultDisease || draftDisease) return

    const persistedDisease = persistedStateRef.current?.draftDisease
    const nextDisease = persistedDisease && diseaseOptionsData?.diseases?.includes(persistedDisease)
      ? persistedDisease
      : defaultDisease

    setDraftDisease(nextDisease)
    setPendingTargetSyncDisease(nextDisease)
    setPendingQuerySyncDisease(nextDisease)
  }, [defaultDisease, diseaseOptionsData?.diseases, draftDisease])

  useEffect(() => {
    if (!targetOptionsData || !draftDisease) return

    const nextIndex = getDefaultIndex(targetOptionsData.index_letters)

    if (pendingTargetSyncDisease === draftDisease) {
      const persistedTargets = persistedStateRef.current?.draftDisease === draftDisease
        ? (persistedStateRef.current?.draftTargets ?? []).filter((item) => allTargetValues.includes(item))
        : []
      setDraftTargets(persistedTargets.length ? persistedTargets : allTargetValues)
      setTargetKeyword('')
      setActiveIndex(nextIndex)
      setTargetPanelOpen(false)
      setPendingTargetSyncDisease(null)
    }

    if (pendingQuerySyncDisease === draftDisease) {
      const persistedQueryTargets = persistedStateRef.current?.queryParams?.disease === draftDisease
        ? normalizeQueryValues(persistedStateRef.current.queryParams.target).filter((item) => allTargetValues.includes(item))
        : []
      skipRealtimeQueryRef.current = true
      setQueryParams({
        disease: draftDisease,
        target: persistedQueryTargets.length ? persistedQueryTargets : allTargetValues,
        page: persistedStateRef.current?.queryParams?.disease === draftDisease
          ? persistedStateRef.current.queryParams.page
          : 1,
        page_size: persistedStateRef.current?.queryParams?.disease === draftDisease
          ? persistedStateRef.current.queryParams.page_size
          : PAGE_SIZE,
        limit: persistedStateRef.current?.queryParams?.disease === draftDisease
          ? persistedStateRef.current.queryParams.limit
          : DRUG_LIMIT,
      })
      if (persistedStateRef.current?.draftDisease === draftDisease) {
        setActiveIndex(persistedStateRef.current.activeIndex || nextIndex)
      }
      setQueryVersion((current) => current + 1)
      setPendingQuerySyncDisease(null)
    }
  }, [
    allTargetValues,
    draftDisease,
    pendingQuerySyncDisease,
    pendingTargetSyncDisease,
    targetOptionsData,
  ])

  useEffect(() => {
    if (!draftDisease) return

    saveProgressPersistedState({
      draftDisease,
      draftTargets,
      activeIndex,
      queryParams,
    })
  }, [activeIndex, draftDisease, draftTargets, queryParams])

  useEffect(() => {
    if (!draftDisease) {
      setQueryParams(null)
      return
    }

    if (
      pendingTargetSyncDisease === draftDisease ||
      pendingQuerySyncDisease === draftDisease
    ) {
      return
    }

    if (skipRealtimeQueryRef.current) {
      skipRealtimeQueryRef.current = false
      return
    }

    const timer = window.setTimeout(() => {
      if (!draftTargets.length) {
        setQueryParams(null)
        return
      }

      setQueryParams((current) => {
        const nextQueryParams = buildProgressQueryParams(draftDisease, draftTargets, current)
        if (
          current?.disease === nextQueryParams.disease &&
          isSameQueryValues(current?.target ?? [], nextQueryParams.target) &&
          current?.page === nextQueryParams.page &&
          current?.page_size === nextQueryParams.page_size &&
          current?.limit === nextQueryParams.limit
        ) {
          return current
        }
        return nextQueryParams
      })
    }, 250)

    return () => window.clearTimeout(timer)
  }, [draftDisease, draftTargets, pendingQuerySyncDisease, pendingTargetSyncDisease])

  const rows = useMemo(() => buildRows(progressData?.lanes ?? []), [progressData?.lanes])
  const columns = useMemo<TableColumnsType<ProgressRow>>(() => {
    const baseColumns: TableColumnsType<ProgressRow> = [
      {
        title: '靶点',
        dataIndex: 'target',
        key: 'target',
        fixed: 'left',
        width: 180,
        render: (_, record) => (
          <Space direction="vertical" size={0}>
            <Typography.Text strong>{record.target}</Typography.Text>
            <Typography.Text type="secondary">{record.drugTotal} 个药物</Typography.Text>
          </Space>
        ),
      },
    ]

    const stageColumns: TableColumnsType<ProgressRow> = STAGE_COLUMNS.map((stage) => ({
      title: stage.label,
      key: stage.key,
      width: 280,
      align: 'left',
      render: (_, record) => {
        const cell = record.cells[stage.key]

        if (!cell.drugs.length) {
          return <Tag bordered={false}>-</Tag>
        }

        return (
          <div className="progress-drug-cell">
            {cell.drugs.map((drug, index) => (
              <DrugCellCard
                key={`${record.target}-${stage.key}-${drug.drug_name || index}-${index}`}
                drug={drug}
              />
            ))}
          </div>
        )
      },
    }))

    return [...baseColumns, ...stageColumns]
  }, [])

  const progressTotal = progressData?.total ?? 0
  const progressPage = progressData?.page ?? 1
  const progressPageSize = progressData?.page_size ?? queryParams?.page_size ?? PAGE_SIZE
  const { ref: measuredTableShellRef, height: tableShellHeight } = useElementHeight<HTMLDivElement>()
  const tableShellNodeRef = useRef<HTMLDivElement | null>(null)
  const [tableHeaderHeight, setTableHeaderHeight] = useState(0)
  const tableShellRef = useCallback((node: HTMLDivElement | null) => {
    tableShellNodeRef.current = node
    measuredTableShellRef(node)
  }, [measuredTableShellRef])

  useLayoutEffect(() => {
    const shellNode = tableShellNodeRef.current
    if (!shellNode) {
      setTableHeaderHeight(0)
      return
    }

    const updateHeaderHeight = () => {
      const headerNode = shellNode.querySelector('.ant-table-header') as HTMLElement | null
      setTableHeaderHeight(headerNode?.clientHeight ?? 0)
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
  }, [columns, rows.length])

  const tableReady = tableShellHeight > 0 && tableHeaderHeight > 0
  const progressScrollY = Math.max(tableShellHeight - tableHeaderHeight, 0)

  const handleToggleTarget = (target: string) => {
    setDraftTargets((current) => (
      current.includes(target)
        ? current.filter((item) => item !== target)
        : [...current, target]
    ))
  }

  const handleSelectAllTargets = () => {
    setDraftTargets(allTargetValues)
  }

  const handleClearAllTargets = () => {
    setDraftTargets([])
  }

  const handleQuery = () => {
    if (!draftDisease || !draftTargets.length) {
      setQueryParams(null)
      return
    }

    setQueryParams((current) => buildProgressQueryParams(draftDisease, draftTargets, current))
    setQueryVersion((current) => current + 1)
    setTargetPanelOpen(false)
  }

  const handleReset = () => {
    setDraftDisease(defaultDisease)
    setDraftTargets([])
    setTargetKeyword('')
    setActiveIndex('#')
    setTargetPanelOpen(false)
    setPendingTargetSyncDisease(defaultDisease || null)
    setPendingQuerySyncDisease(defaultDisease || null)
    setQueryParams(null)
  }

  const handleExport = async () => {
    if (!queryParams) return

    try {
      setExporting(true)
      const response = await progressApi.exportLandscape({
        disease: queryParams.disease,
        target: queryParams.target,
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
    <div className="app-content progress-page">
      {contextHolder}

      <Card className="panel progress-filter-card" styles={{ body: { padding: 16 } }}>
        <Space direction="vertical" size={16} style={{ width: '100%' }}>
          <Space wrap size={12} align="start" style={{ width: '100%' }}>
            <Space direction="vertical" size={6}>
              <Typography.Text type="secondary">疾病</Typography.Text>
              <Select
                value={draftDisease || undefined}
                showSearch
                virtual
                placeholder="选择疾病"
                style={{ width: 320 }}
                listHeight={360}
                optionFilterProp="label"
                popupClassName="progress-disease-dropdown"
                options={diseaseSelectOptions}
                optionRender={(option) => (
                  <Tooltip title={option.data.label} mouseEnterDelay={0.5} placement="top">
                    <span>{option.data.label}</span>
                  </Tooltip>
                )}
                labelRender={({ value }) => (
                  <Tooltip title={typeof value === 'string' ? value : ''} mouseEnterDelay={0.5}>
                    <span className="progress-disease-selection">
                      {typeof value === 'string' ? value : ''}
                    </span>
                  </Tooltip>
                )}
                onChange={(value) => {
                  const nextDisease = String(value ?? '')
                  setDraftDisease(nextDisease)
                  setDraftTargets([])
                  setPendingTargetSyncDisease(nextDisease)
                  setPendingQuerySyncDisease(nextDisease)
                  setTargetKeyword('')
                  setActiveIndex('#')
                  setTargetPanelOpen(false)
                }}
              />
            </Space>

            <Space direction="vertical" size={6}>
              <Typography.Text type="secondary">靶点</Typography.Text>
              <TargetSelector
                open={targetPanelOpen}
                disabled={!draftDisease}
                options={targetOptionsData?.targets ?? []}
                selectedTargets={draftTargets}
                keyword={targetKeyword}
                activeIndex={activeIndex}
                onOpenChange={setTargetPanelOpen}
                onKeywordChange={setTargetKeyword}
                onActiveIndexChange={setActiveIndex}
                onToggleTarget={handleToggleTarget}
                onSelectAll={handleSelectAllTargets}
                onClearAll={handleClearAllTargets}
              />
            </Space>

            <Space direction="vertical" size={6} style={{ marginLeft: 'auto' }}>
              <Typography.Text type="secondary" style={{ visibility: 'hidden' }}>
                操作
              </Typography.Text>
              <Space>
                <Button type="primary" icon={<SearchOutlined />} onClick={handleQuery} disabled={!draftDisease || !draftTargets.length}>
                  查询
                </Button>
                <Button icon={<ReloadOutlined />} onClick={handleReset} disabled={!diseaseOptionsData?.diseases?.length}>
                  重置
                </Button>
                <Button
                  icon={<FileExcelOutlined />}
                  onClick={handleExport}
                  loading={exporting}
                  disabled={!queryParams || !progressData?.total_drugs}
                >
                  导出 Excel
                </Button>
              </Space>
            </Space>
          </Space>

          {/* <Space wrap>
            <Tag color="blue">{draftDisease || '未选择疾病'}</Tag>
            <Tag>{draftTargets.length ? `${draftTargets.length} 个靶点` : '未选择靶点'}</Tag>
          </Space> */}
        </Space>
      </Card>

      <Card className="panel progress-main-card" styles={{
        body: {
          // paddingBottom: 0,
          // paddingTop:0
        }
      }}>
          <Typography.Paragraph type="secondary" style={{ marginTop: 0 }}>
            {progressData
              ? `当前疾病为 ${queryParams?.disease ?? ''}，展示 ${progressData.total} 个靶点和 ${progressData.total_drugs} 条药物记录。`
              : '选择疾病和靶点后查看阶段矩阵。'}
          </Typography.Paragraph>

          {isFetching && !progressData ? (
            <ProgressLandscapeSkeleton />
          ) : !rows.length ? (
            <Empty description="暂无相关研发药品" />
          ) : (
            <>
              <div ref={tableShellRef} className="table-scroll-shell">
                <Table<ProgressRow>
                  rowKey="key"
                  sticky
                  bordered
                  pagination={false}
                  className="progress-landscape-table"
                  style={{ visibility: tableReady ? 'visible' : 'hidden' }}
                  columns={columns}
                  dataSource={rows}
                  scroll={{
                    x: 180 + STAGE_COLUMNS.length * 280,
                    y: progressScrollY,
                  }}
                />
              </div>

              <div className="result-pagination">
                <Pagination
                  current={progressPage}
                  pageSize={progressPageSize}
                  total={progressTotal}
                  showSizeChanger
                  showTotal={(total) => `共 ${total} 条`}
                  pageSizeOptions={['20', '50', '100']}
                  onChange={(page, pageSize) => {
                    if (!queryParams) return
                    setQueryParams((current) => ({
                      ...current!,
                      page,
                      page_size: pageSize,
                    }))
                  }}
                />
              </div>
            </>
          )}
      </Card>
    </div>
  )
}
