import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ArrowLeft, Calculator, FileDown, FilePlus2, GitCompare, Pencil, Plus, Save, Trash2 } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'
import { StatusBadge } from '@/components/StatusBadge'
import { ScheduleCalendar } from '@/features/calendar/ScheduleCalendar'
import { GuidedShiftEditor, type ScalePresetType } from '@/features/calculator/GuidedShiftEditor'
import { LegalReferencePopover } from '@/features/calculator/LegalReferencePopover'
import {
  clearCalculatorDraft,
  deleteLocalCalculation,
  loadCalculatorDraft,
  loadLocalCalculations,
  saveCalculatorDraft,
  upsertLocalCalculation,
  type LocalSavedCalculation,
} from '@/features/calculator/savedCalculations'
import type { CycleDayInput, FindingItem, InlineModelInput, SimulationResult } from '@/types/api'

interface GroupedFinding {
  key: string
  sample: FindingItem
  count: number
  dates: string[]
}

function groupFindingsByMotif(findings: FindingItem[]): GroupedFinding[] {
  const map = new Map<string, GroupedFinding>()
  for (const f of findings) {
    const key = `${f.rule_code}|${f.status_impact}|${f.limit_value}`
    const formattedDate = f.occurrence_date ? f.occurrence_date.split('-').reverse().join('/') : null
    const existing = map.get(key)
    if (existing) {
      existing.count += 1
      if (formattedDate && !existing.dates.includes(formattedDate)) {
        existing.dates.push(formattedDate)
      }
    } else {
      map.set(key, {
        key,
        sample: f,
        count: 1,
        dates: formattedDate ? [formattedDate] : [],
      })
    }
  }
  return Array.from(map.values())
}

interface PublicTemplateItem {
  code: string
  name: string
  description: string
  cycle_type: string
  legal_profile_code: string
  cycle_days: CycleDayInput[]
}

interface LegalProfileItem {
  code: string
  name: string
  is_homologated: boolean
}

function buildPresetCycle(
  type: ScalePresetType,
  start: string,
  end: string,
  endDayOffset: number,
  breakStart: string,
  breakEnd: string,
): { cycle_type: string; legal_profile_code: string; cycle_days: CycleDayInput[] } {
  const workEvent = {
    type: 'WORK' as const,
    start,
    end,
    end_day_offset: endDayOffset,
    breaks:
      breakStart && breakEnd
        ? [
            {
              start: breakStart,
              end: breakEnd,
              start_day_offset: endDayOffset === 1 && breakStart < start ? 1 : 0,
              end_day_offset: endDayOffset === 1 && breakEnd < start ? 1 : 0,
              paid: false,
            },
          ]
        : [],
  }

  if (type === '12x36') {
    return {
      cycle_type: 'continuous',
      legal_profile_code: 'CLT_URBAN_12X36',
      cycle_days: [
        { index: 0, day_type: 'WORK', events: [workEvent] },
        { index: 1, day_type: 'REST_CYCLE', events: [] },
      ],
    }
  }

  const workCount = type === '5x2' || type === '5x1' ? 5 : 6
  const restCount = type === '5x2' || type === '6x2' ? 2 : 1
  const total = workCount + restCount
  const cycle_days: CycleDayInput[] = Array.from({ length: total }, (_, index) =>
    index < workCount
      ? { index, day_type: 'WORK', events: [workEvent] }
      : { index, day_type: 'REST_WEEKLY', events: [] },
  )
  return {
    cycle_type: total === 7 ? 'weekly' : 'custom',
    legal_profile_code: 'CLT_URBAN_GENERAL',
    cycle_days,
  }
}

const DEFAULT_5X2: InlineModelInput = {
  name: 'Escala 5x2 Padrão',
  cycle_type: 'weekly',
  anchor_date: '2027-01-04',
  timezone: 'America/Cuiaba',
  legal_profile_code: 'CLT_URBAN_GENERAL',
  contractual_weekly_minutes: null,
  post_transition_weekly_minutes: null,
  allow_overtime: false,
  has_collective_agreement: false,
  sunday_policy: 'general',
  strict_5x2: false,
  transition_policy_homologated: true,
  compensatory_rest_regime: false,
  cycle_days: buildPresetCycle('5x2', '08:00', '17:00', 0, '12:00', '13:00').cycle_days,
}

export function CalculatorPage() {
  const { user, activeTenant } = useAuth()
  const [initialDraft] = useState(() => loadCalculatorDraft())
  const [scaleType, setScaleType] = useState<ScalePresetType>(initialDraft?.scaleType ?? '5x2')
  const [shiftStart, setShiftStart] = useState(initialDraft?.shiftStart ?? '08:00')
  const [shiftEnd, setShiftEnd] = useState(initialDraft?.shiftEnd ?? '17:00')
  const [shiftEndOffset, setShiftEndOffset] = useState(initialDraft?.shiftEndOffset ?? 0)
  const [breakStart, setBreakStart] = useState(initialDraft?.breakStart ?? '12:00')
  const [breakEnd, setBreakEnd] = useState(initialDraft?.breakEnd ?? '13:00')

  const [model, setModel] = useState<InlineModelInput>(initialDraft?.model ?? DEFAULT_5X2)
  const [periodStart, setPeriodStart] = useState(initialDraft?.periodStart ?? '2027-01-01')
  const [periodEnd, setPeriodEnd] = useState(initialDraft?.periodEnd ?? '2027-12-31')
  const [panoramaMode, setPanoramaMode] = useState<'monthly' | 'annual'>(initialDraft?.panoramaMode ?? 'monthly')
  const [result, setResult] = useState<SimulationResult | null>(initialDraft?.result ?? null)
  const [editingId, setEditingId] = useState<string | null>(initialDraft?.editingId ?? null)
  const [viewMode, setViewMode] = useState<'list' | 'editor'>(initialDraft?.viewMode ?? 'list')
  const [savedCalculations, setSavedCalculations] = useState<LocalSavedCalculation[]>(() => loadLocalCalculations())
  const [saveMessage, setSaveMessage] = useState<string | null>(null)

  useEffect(() => {
    saveCalculatorDraft({
      scaleType,
      shiftStart,
      shiftEnd,
      shiftEndOffset,
      breakStart,
      breakEnd,
      model,
      periodStart,
      periodEnd,
      panoramaMode,
      result,
      editingId,
      viewMode,
      updatedAt: new Date().toISOString(),
    })
  }, [
    scaleType,
    shiftStart,
    shiftEnd,
    shiftEndOffset,
    breakStart,
    breakEnd,
    model,
    periodStart,
    periodEnd,
    panoramaMode,
    result,
    editingId,
    viewMode,
  ])

  const { data: templates = [] } = useQuery({
    queryKey: ['public-templates'],
    queryFn: () => apiFetch<PublicTemplateItem[]>('/templates'),
  })

  const { data: profiles = [] } = useQuery({
    queryKey: ['legal-profiles'],
    queryFn: () => apiFetch<LegalProfileItem[]>('/legal-profiles'),
  })

  const syncCycleWithTimes = (
    nextScale: ScalePresetType,
    s: string,
    e: string,
    off: number,
    bs: string,
    be: string,
  ) => {
    const built = buildPresetCycle(nextScale, s, e, off, bs, be)
    setModel((prev) => ({
      ...prev,
      cycle_type: built.cycle_type,
      legal_profile_code: built.legal_profile_code,
      contractual_weekly_minutes: null,
      cycle_days: built.cycle_days,
    }))
  }

  const handleSelectScaleType = (nextType: ScalePresetType) => {
    setScaleType(nextType)
    if (nextType === '12x36') {
      setShiftStart('07:00')
      setShiftEnd('19:00')
      setShiftEndOffset(0)
      setBreakStart('13:00')
      setBreakEnd('14:00')
      syncCycleWithTimes('12x36', '07:00', '19:00', 0, '13:00', '14:00')
    } else {
      const s = '08:00'
      const e = nextType === '6x1' ? '16:20' : '17:00'
      setShiftStart(s)
      setShiftEnd(e)
      setShiftEndOffset(0)
      setBreakStart('12:00')
      setBreakEnd('13:00')
      syncCycleWithTimes(nextType, s, e, 0, '12:00', '13:00')
    }
  }

  const handleGuidedTimesChange = (patch: {
    start?: string
    end?: string
    endDayOffset?: number
    breakStart?: string
    breakEnd?: string
  }) => {
    const ns = patch.start ?? shiftStart
    const ne = patch.end ?? shiftEnd
    const noff = patch.endDayOffset ?? shiftEndOffset
    const nbs = patch.breakStart ?? breakStart
    const nbe = patch.breakEnd ?? breakEnd
    setShiftStart(ns)
    setShiftEnd(ne)
    setShiftEndOffset(noff)
    setBreakStart(nbs)
    setBreakEnd(nbe)
    syncCycleWithTimes(scaleType, ns, ne, noff, nbs, nbe)
  }

  const simulateMutation = useMutation({
    mutationFn: async (overrideModel?: InlineModelInput) => {
      const targetModel = overrideModel ?? model
      if (!periodStart || !periodEnd || !targetModel.anchor_date) {
        throw new Error('Preencha as datas de início, fim e data âncora antes de validar.')
      }
      if (periodEnd < periodStart) {
        throw new Error('A data final da simulação não pode ser anterior à data inicial.')
      }
      const endpoint = user && activeTenant ? '/simulations' : '/simulations/public'
      return apiFetch<SimulationResult>(endpoint, {
        method: 'POST',
        body: JSON.stringify({
          model: targetModel,
          period: { start: periodStart, end: periodEnd },
          persist: Boolean(user && activeTenant),
          panorama_mode: panoramaMode,
        }),
      })
    },
    onSuccess: (data) => {
      setResult(data)
      setSaveMessage(null)
    },
  })

  const saveCalculationMutation = useMutation({
    mutationFn: async () => {
      if (!periodStart || !periodEnd || !model.anchor_date) {
        throw new Error('Preencha as datas de início, fim e data âncora antes de salvar.')
      }
      if (periodEnd < periodStart) {
        throw new Error('A data final da simulação não pode ser anterior à data inicial.')
      }
      let res: SimulationResult
      if (user && activeTenant) {
        res = await apiFetch<SimulationResult>('/simulations', {
          method: 'POST',
          body: JSON.stringify({
            model,
            period: { start: periodStart, end: periodEnd },
            persist: true,
            panorama_mode: panoramaMode,
          }),
        })
      } else {
        res = await apiFetch<SimulationResult>('/simulations/public', {
          method: 'POST',
          body: JSON.stringify({
            model,
            period: { start: periodStart, end: periodEnd },
            persist: false,
            panorama_mode: panoramaMode,
          }),
        })
      }
      setResult(res)
      const targetId = editingId ?? `calc-${Date.now()}`
      const nowIso = new Date().toISOString()
      const existingItem = savedCalculations.find((c) => c.id === targetId)
      const updatedList = upsertLocalCalculation({
        id: targetId,
        calculation_name: model.name.trim() || `Escala ${scaleType}`,
        status: res.status,
        period_start: periodStart,
        period_end: res.effective_period_end || periodEnd,
        legal_profile_code: model.legal_profile_code,
        totals: res.totals,
        shift_summary: {
          start: shiftStart,
          end: shiftEnd,
          end_day_offset: shiftEndOffset,
          break_start: breakStart,
          break_end: breakEnd,
        },
        reconciliation: res.annual_reconciliation
          ? {
              periods_count: res.annual_reconciliation.periods_count,
              total_days: res.annual_reconciliation.total_days,
              total_cap_seconds: res.annual_reconciliation.total_cap_seconds ?? 0,
              total_cap_formatted: res.annual_reconciliation.total_cap_formatted,
              total_legal_work_formatted: res.annual_reconciliation.total_legal_work_formatted,
              total_work_formatted: res.annual_reconciliation.total_work_formatted,
              total_positive_seconds: res.annual_reconciliation.total_positive_seconds ?? 0,
              total_positive_formatted: res.annual_reconciliation.total_positive_formatted,
              total_negative_seconds: res.annual_reconciliation.total_negative_seconds ?? 0,
              total_negative_formatted: res.annual_reconciliation.total_negative_formatted,
              net_balance_seconds: res.annual_reconciliation.net_balance_seconds,
              net_balance_formatted: res.annual_reconciliation.net_balance_formatted,
              reconciliation_status: res.annual_reconciliation.reconciliation_status,
            }
          : undefined,
        findings: res.findings.map((f) => ({
          rule_code: f.rule_code,
          message: f.message,
          status_impact: f.status_impact,
          suggestion: f.suggestion,
          legal_basis: f.legal_basis,
        })),
        created_at: existingItem?.created_at ?? nowIso,
        updated_at: nowIso,
        snapshot: {
          scaleType,
          shiftStart,
          shiftEnd,
          shiftEndOffset,
          breakStart,
          breakEnd,
          model,
          periodStart,
          periodEnd,
          panoramaMode,
          result: res,
        },
      })
      setSavedCalculations(updatedList)
      setEditingId(targetId)
      return res
    },
    onSuccess: () => {
      setSaveMessage(`Cálculo "${model.name.trim() || `Escala ${scaleType}`}" salvo na grade e pronto para comparativo!`)
    },
  })

  const handleNewCalculation = () => {
    clearCalculatorDraft()
    setEditingId(null)
    setScaleType('5x2')
    setShiftStart('08:00')
    setShiftEnd('17:00')
    setShiftEndOffset(0)
    setBreakStart('12:00')
    setBreakEnd('13:00')
    setModel({ ...DEFAULT_5X2, name: 'Novo Cálculo' })
    setPeriodStart('2027-01-01')
    setPeriodEnd('2027-12-31')
    setPanoramaMode('monthly')
    setResult(null)
    setSaveMessage(null)
    setViewMode('editor')
  }

  const handleEditSavedCalculation = (item: LocalSavedCalculation) => {
    if (item.snapshot) {
      const s = item.snapshot
      setScaleType(s.scaleType)
      setShiftStart(s.shiftStart)
      setShiftEnd(s.shiftEnd)
      setShiftEndOffset(s.shiftEndOffset)
      setBreakStart(s.breakStart)
      setBreakEnd(s.breakEnd)
      setModel(s.model)
      setPeriodStart(s.periodStart)
      setPeriodEnd(s.periodEnd)
      setPanoramaMode(s.panoramaMode)
      setResult(s.result)
    } else {
      setModel((prev) => ({
        ...prev,
        name: item.calculation_name,
        legal_profile_code: item.legal_profile_code,
      }))
      setPeriodStart(item.period_start)
      setPeriodEnd(item.period_end)
      setResult(null)
    }
    setEditingId(item.id)
    setViewMode('editor')
    setSaveMessage(`Editando "${item.calculation_name}". Altere os parâmetros e clique em Salvar Cálculo para atualizar.`)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleDeleteSavedCalculation = (id: string) => {
    const updated = deleteLocalCalculation(id)
    setSavedCalculations(updated)
    if (editingId === id) {
      setEditingId(null)
    }
  }

  const handleExportPdf = () => {
    const prevTitle = document.title
    document.title = `Relatorio_${(model.name || 'Escala').replace(/\s+/g, '_')}_${periodStart}_${periodEnd}`
    window.print()
    document.title = prevTitle
  }

  const applyFindingFix = (ruleCode: string) => {
    if (ruleCode === 'RN036B') {
      const nextModel: InlineModelInput = { ...model, has_collective_agreement: true }
      setModel(nextModel)
      simulateMutation.mutate(nextModel)
      return
    }
    if (ruleCode === 'RN007') {
      const isNightShift = shiftEndOffset === 1 || shiftStart >= '18:00'
      const nextBs = isNightShift ? '00:00' : '12:00'
      const nextBe = isNightShift ? '01:00' : '13:00'
      setBreakStart(nextBs)
      setBreakEnd(nextBe)
      const built = buildPresetCycle(scaleType, shiftStart, shiftEnd, shiftEndOffset, nextBs, nextBe)
      const nextModel: InlineModelInput = {
        ...model,
        cycle_type: built.cycle_type,
        legal_profile_code: built.legal_profile_code,
        cycle_days: built.cycle_days,
      }
      setModel(nextModel)
      simulateMutation.mutate(nextModel)
      return
    }
    if (ruleCode === 'RN003' || ruleCode === 'RN004' || ruleCode === 'RN036C') {
      const nextModel: InlineModelInput = {
        ...model,
        allow_overtime: true,
        has_collective_agreement: true,
      }
      setModel(nextModel)
      simulateMutation.mutate(nextModel)
    }
  }

  const saveModelMutation = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; name: string }>('/models', {
        method: 'POST',
        body: JSON.stringify({
          name: model.name,
          regime: model.cycle_type,
          legal_profile_code: model.legal_profile_code,
          timezone: model.timezone,
          cycle_type: model.cycle_type,
          anchor_date: model.anchor_date,
          contractual_weekly_minutes: model.contractual_weekly_minutes,
          allow_overtime: model.allow_overtime,
          has_collective_agreement: model.has_collective_agreement,
          sunday_policy: model.sunday_policy,
          cycle_days: model.cycle_days,
        }),
      }),
    onSuccess: (data) => {
      setSaveMessage(`Modelo "${data.name}" salvo na biblioteca da empresa!`)
    },
  })

  const applyTemplate = (code: string) => {
    const tpl = templates.find((t) => t.code === code)
    if (!tpl) return
    setModel((prev) => ({
      ...prev,
      name:
        prev.name === 'Escala 5x2 Padrão' || prev.name === 'Novo Cálculo' || !prev.name.trim()
          ? tpl.name
          : prev.name,
      cycle_type: tpl.cycle_type,
      legal_profile_code: tpl.legal_profile_code,
      cycle_days: tpl.cycle_days,
    }))
    if (code.includes('12X36')) {
      setScaleType('12x36')
      const ev = tpl.cycle_days[0]?.events[0]
      if (ev) {
        setShiftStart(ev.start)
        setShiftEnd(ev.end)
        setShiftEndOffset(ev.end_day_offset)
        setBreakStart(ev.breaks[0]?.start || '')
        setBreakEnd(ev.breaks[0]?.end || '')
      }
    }
  }

  const updateCycleDay = (idx: number, patch: Partial<CycleDayInput>) => {
    setModel((prev) => ({
      ...prev,
      cycle_days: prev.cycle_days.map((d, i) => (i === idx ? { ...d, ...patch } : d)),
    }))
  }

  const toggleDayWork = (idx: number, isWork: boolean) => {
    if (isWork) {
      updateCycleDay(idx, {
        day_type: 'WORK',
        events: [
          {
            type: 'WORK',
            start: shiftStart,
            end: shiftEnd,
            end_day_offset: shiftEndOffset,
            breaks:
              breakStart && breakEnd
                ? [{ start: breakStart, end: breakEnd, start_day_offset: 0, end_day_offset: 0, paid: false }]
                : [],
          },
        ],
      })
    } else {
      updateCycleDay(idx, { day_type: 'REST_WEEKLY', events: [] })
    }
  }

  const renderSavedCalculationsGrid = () => (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm print:hidden">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            Cálculos Já Lançados ({savedCalculations.length})
          </h2>
          <p className="text-xs text-slate-500">
            Selecione um cálculo para editar ou crie um novo cálculo. O rascunho em aberto é preservado automaticamente até salvar.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/comparativo"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-brand-700 hover:bg-slate-50"
          >
            <GitCompare className="h-3.5 w-3.5" /> Confrontar Cálculos
          </Link>
          <button
            type="button"
            onClick={handleNewCalculation}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            <FilePlus2 className="h-3.5 w-3.5" /> + Novo Cálculo
          </button>
        </div>
      </div>

      {savedCalculations.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-600">
          <p className="mb-3">Nenhum cálculo salvo ainda.</p>
          <button
            type="button"
            onClick={handleNewCalculation}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            <FilePlus2 className="h-4 w-4" /> Criar Primeiro Cálculo
          </button>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-600">
              <tr>
                <th className="px-3 py-2">Nome do Cálculo</th>
                <th className="px-3 py-2">Período</th>
                <th className="px-3 py-2">Perfil</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2 text-right">Horas Legais</th>
                <th className="px-3 py-2 text-right">Irregularidades</th>
                <th className="px-3 py-2 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {savedCalculations.map((item) => {
                const isEditing = editingId === item.id && viewMode === 'editor'
                return (
                  <tr key={item.id} className={isEditing ? 'bg-brand-50/50' : 'hover:bg-slate-50'}>
                    <td className="px-3 py-2 font-semibold text-slate-900">{item.calculation_name}</td>
                    <td className="px-3 py-2 text-slate-600">
                      {item.period_start.split('-').reverse().join('/')} a{' '}
                      {item.period_end.split('-').reverse().join('/')}
                    </td>
                    <td className="px-3 py-2 text-slate-600">{item.legal_profile_code || '—'}</td>
                    <td className="px-3 py-2">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="px-3 py-2 text-right font-medium text-slate-800">
                      {item.totals.total_legal_work_formatted || item.totals.total_work_formatted}
                    </td>
                    <td className="px-3 py-2 text-right text-slate-600">{item.findings.length}</td>
                    <td className="px-3 py-2 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleEditSavedCalculation(item)}
                          className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                        >
                          <Pencil className="h-3 w-3" /> Editar
                        </button>
                        {isEditing && (
                          <button
                            type="button"
                            onClick={() => saveCalculationMutation.mutate()}
                            disabled={saveCalculationMutation.isPending}
                            className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            <Save className="h-3 w-3" /> Salvar
                          </button>
                        )}
                        <button
                          type="button"
                          title="Excluir cálculo"
                          onClick={() => handleDeleteSavedCalculation(item.id)}
                          className="rounded p-1 text-slate-400 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )

  if (viewMode === 'list') {
    const hasOpenDraft = Boolean(result || editingId || model.name !== DEFAULT_5X2.name)
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Calculadora de Escalas Independente</h1>
            <p className="text-sm text-slate-600">
              Gerencie os cálculos lançados, edite simulações existentes ou crie um novo cálculo.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {hasOpenDraft && (
              <button
                type="button"
                onClick={() => setViewMode('editor')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-brand-300 bg-brand-50 px-4 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-100"
              >
                <Pencil className="h-4 w-4" /> Continuar Rascunho ({model.name || 'Sem nome'})
              </button>
            )}
            <button
              type="button"
              onClick={handleNewCalculation}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
            >
              <FilePlus2 className="h-4 w-4" /> Novo Cálculo
            </button>
          </div>
        </div>

        {renderSavedCalculationsGrid()}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Calculadora de Escalas Independente</h1>
          <p className="text-sm text-slate-600">
            Configure com validação preventiva em tempo real e simule sem precisar cadastrar funcionários.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <button
            type="button"
            onClick={() => setViewMode('list')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" />
            Grade de Cálculos ({savedCalculations.length})
          </button>
          <button
            type="button"
            onClick={handleNewCalculation}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <FilePlus2 className="h-4 w-4" />
            Novo Cálculo
          </button>
          {user && activeTenant && (
            <button
              type="button"
              onClick={() => saveModelMutation.mutate()}
              disabled={saveModelMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Save className="h-4 w-4" />
              Salvar na Biblioteca
            </button>
          )}
          <button
            type="button"
            onClick={() => saveCalculationMutation.mutate()}
            disabled={saveCalculationMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg border border-brand-300 bg-brand-50 px-4 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-100 disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            {saveCalculationMutation.isPending
              ? 'Salvando...'
              : editingId
                ? 'Atualizar Cálculo'
                : 'Salvar Cálculo'}
          </button>
          {result && (
            <button
              type="button"
              onClick={handleExportPdf}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileDown className="h-4 w-4" />
              Gerar PDF
            </button>
          )}
          <button
            type="button"
            onClick={() => simulateMutation.mutate(undefined)}
            disabled={simulateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            <Calculator className="h-4 w-4" />
            {simulateMutation.isPending ? 'Validando...' : 'Validar Escala'}
          </button>
        </div>
      </div>

      {saveMessage && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800 print:hidden">
          <span>{saveMessage}</span>
          <Link to="/comparativo" className="font-bold underline hover:text-emerald-950">
            Abrir Comparativo de Cálculos →
          </Link>
        </div>
      )}

      {(simulateMutation.error || saveModelMutation.error || saveCalculationMutation.error) && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-2.5 text-sm font-medium text-rose-800 print:hidden">
          {((simulateMutation.error || saveModelMutation.error || saveCalculationMutation.error) as Error).message}
        </div>
      )}

      {/* Print-only Report Summary Header */}
      <div className="hidden rounded-xl border border-slate-300 bg-white p-4 print:block">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-3">
          <div>
            <h2 className="text-base font-bold text-slate-900">Relatório de Cálculo e Validação de Escala</h2>
            <p className="text-xs text-slate-600">
              Cálculo: <strong>{model.name}</strong> · Perfil:{' '}
              <strong>
                {profiles.find((p) => p.code === model.legal_profile_code)?.name || model.legal_profile_code || 'Não especificado'}
              </strong>
            </p>
          </div>
          <div className="text-right text-[11px] text-slate-500">
            <div>Emitido em {new Date().toLocaleDateString('pt-BR')}</div>
            <div>Panorama: {panoramaMode === 'annual' ? 'Anual (12 Períodos)' : 'Mensal'}</div>
          </div>
        </div>
        <div className="mt-2 grid grid-cols-3 gap-2 text-xs text-slate-700">
          <div>
            Período: <strong>{periodStart.split('-').reverse().join('/')} a {(result?.effective_period_end || periodEnd).split('-').reverse().join('/')}</strong>
          </div>
          <div>
            Data Âncora: <strong>{model.anchor_date.split('-').reverse().join('/')}</strong>
          </div>
          <div>
            ACT/CCT: <strong>{model.has_collective_agreement ? 'Sim' : 'Não'}</strong> · H.E.:{' '}
            <strong>{model.allow_overtime ? 'Autorizadas' : 'Não'}</strong>
          </div>
        </div>
        <div className="mt-3 grid grid-cols-4 gap-2 border-t border-slate-200 pt-3 text-xs">
          <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2">
            <div className="text-[10px] font-bold uppercase tracking-wide text-emerald-800">Entrada</div>
            <div className="text-base font-bold text-slate-900">{shiftStart || '—'}</div>
          </div>
          <div className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2">
            <div className="text-[10px] font-bold uppercase tracking-wide text-amber-800">Intervalo Início</div>
            <div className="text-base font-bold text-slate-900">{breakStart || 'Sem intervalo'}</div>
          </div>
          <div className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2">
            <div className="text-[10px] font-bold uppercase tracking-wide text-amber-800">Intervalo Fim</div>
            <div className="text-base font-bold text-slate-900">{breakEnd || '—'}</div>
          </div>
          <div className="rounded-lg border border-sky-300 bg-sky-50 px-3 py-2">
            <div className="text-[10px] font-bold uppercase tracking-wide text-sky-800">Saída</div>
            <div className="text-base font-bold text-slate-900">
              {shiftEnd || '—'}
              {shiftEndOffset === 1 ? ' (+1)' : ''}
            </div>
          </div>
        </div>
      </div>

      {/* Top Header Card: Normative Parameters & Period */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm print:hidden">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-900">Parâmetros Normativos e Período do Cálculo</h2>
          <div className="flex flex-wrap items-center gap-3">
            <LegalReferencePopover />
            <Link
              to="/comparativo"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
            >
              <GitCompare className="h-3.5 w-3.5" /> Confrontar Cálculos Salvos →
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Nome do Cálculo / Modelo</label>
            <input
              type="text"
              value={model.name}
              onChange={(e) => setModel({ ...model, name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Perfil Normativo</label>
            <select
              value={model.legal_profile_code}
              onChange={(e) => setModel({ ...model, legal_profile_code: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Não especificado (Inconclusivo)</option>
              {profiles.map((p) => (
                <option key={p.code} value={p.code}>
                  {p.name} {!p.is_homologated ? '(Não Homologado)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Início Simulação</label>
            <input
              type="date"
              value={periodStart}
              onChange={(e) => setPeriodStart(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Fim Simulação</label>
            <input
              type="date"
              value={periodEnd}
              onChange={(e) => setPeriodEnd(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Data Âncora</label>
            <input
              type="date"
              value={model.anchor_date}
              onChange={(e) => setModel({ ...model, anchor_date: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Timezone</label>
            <select
              value={model.timezone}
              onChange={(e) => setModel({ ...model, timezone: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
            >
              <option value="America/Cuiaba">America/Cuiaba</option>
              <option value="America/Sao_Paulo">America/Sao_Paulo</option>
              <option value="America/Manaus">America/Manaus</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Teto após 16/12/2026</label>
            <select
              value={model.post_transition_weekly_minutes ?? ''}
              onChange={(e) =>
                setModel({
                  ...model,
                  post_transition_weekly_minutes: e.target.value ? Number(e.target.value) : null,
                })
              }
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
            >
              <option value="">Padrão EC 141 (42h/sem, divisor 210)</option>
              <option value="2400">40h/sem a partir de 16/12/2026 (divisor 200)</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Carregar Template</label>
            <select
              aria-label="Carregar Template"
              defaultValue=""
              onChange={(e) => applyTemplate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="" disabled>
                Selecione um modelo base...
              </option>
              {templates.map((t) => (
                <option key={t.code} value={t.code}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap gap-6 text-xs">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={model.has_collective_agreement}
                onChange={(e) => setModel({ ...model, has_collective_agreement: e.target.checked })}
              />
              <span>Possui instrumento coletivo (ACT/CCT) válido</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={model.allow_overtime}
                onChange={(e) => setModel({ ...model, allow_overtime: e.target.checked })}
              />
              <span>Autorizar horas extras na simulação</span>
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-700">Panorama:</span>
            <div className="inline-flex rounded-lg border border-slate-300 bg-slate-50 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setPanoramaMode('monthly')}
                className={`rounded-md px-3 py-1 font-semibold transition ${
                  panoramaMode === 'monthly'
                    ? 'bg-white text-brand-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Mensal (Período)
              </button>
              <button
                type="button"
                onClick={() => setPanoramaMode('annual')}
                className={`rounded-md px-3 py-1 font-semibold transition ${
                  panoramaMode === 'annual'
                    ? 'bg-white text-brand-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Anual (12 Períodos + Encontro de Contas)
              </button>
            </div>
          </div>
        </div>
        {panoramaMode === 'annual' && (
          <p className="mt-2 text-[11px] text-brand-700">
            Projeção anual ativa: a partir da data inicial ({periodStart.split('-').reverse().join('/')}), o sistema
            projeta 12 períodos aquisitivos mensais consecutivos (ex.: dia {periodStart.slice(8, 10)} ao dia anterior do
            mês seguinte) e apura o encontro de contas entre horas positivas e negativas.
          </p>
        )}
      </div>

      {/* Guided Visual Shift Editor with Preventive Insights */}
      <div className="print:hidden">
        <GuidedShiftEditor
          scaleType={scaleType}
          onSelectScaleType={handleSelectScaleType}
          start={shiftStart}
          end={shiftEnd}
          endDayOffset={shiftEndOffset}
          breakStart={breakStart}
          breakEnd={breakEnd}
          onChangeTimes={handleGuidedTimesChange}
        />
      </div>

      {/* Results Section (Emphasized) */}
      {result && (
        <div className="space-y-6">
          <div className="rounded-xl border-2 border-brand-200 bg-white p-6 shadow-md">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <h2 className="text-lg font-bold text-slate-900">Resultado da Validação</h2>
                <StatusBadge status={result.status} />
              </div>
              <div className="text-xs text-slate-500">
                Regras: <code>{result.ruleset_version}</code> | Hash: <code>{result.input_hash.slice(0, 12)}</code>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">
                  {result.totals.total_legal_work_formatted && result.totals.total_legal_work_formatted !== result.totals.total_work_formatted
                    ? 'Horas Legais (c/ Ficta)'
                    : 'Horas Trabalhadas'}
                </div>
                <div className="text-lg font-bold text-slate-900">
                  {result.totals.total_legal_work_formatted || result.totals.total_work_formatted}
                </div>
                {result.totals.total_legal_work_formatted && result.totals.total_legal_work_formatted !== result.totals.total_work_formatted && (
                  <div className="text-[11px] text-slate-500">
                    Físicas: {result.totals.total_work_formatted}
                  </div>
                )}
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Horas Noturnas (Ficta 8/7)</div>
                <div className="text-lg font-bold text-slate-900">
                  {result.totals.total_night_legal_formatted || `${result.totals.total_night_equivalent_hours}h`}
                </div>
                {result.totals.total_night_physical_formatted && (
                  <div className="text-[11px] text-slate-500">
                    Físicas: {result.totals.total_night_physical_formatted}
                  </div>
                )}
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Dias Trabalhados / Folgas</div>
                <div className="text-lg font-bold text-slate-900">
                  {result.totals.total_work_days} / {result.totals.total_rest_days}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Menor Interjornada</div>
                <div className="text-lg font-bold text-slate-900">
                  {result.totals.min_inter_shift_rest_formatted || '-'}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Sequência Máxima</div>
                <div className="text-lg font-bold text-slate-900">{result.totals.max_consecutive_work_days} dias</div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Domingos (Trab. / Folga)</div>
                <div className="text-lg font-bold text-slate-900">
                  {result.totals.sundays_worked} / {result.totals.sundays_rested}
                </div>
              </div>
            </div>
          </div>

          {/* Legal Period Split Breakdown (Emphasized) */}
          {result.legal_period_metrics && result.legal_period_metrics.length > 0 && (
            <div className="rounded-xl border-2 border-slate-300 bg-white p-6 shadow-md">
              <h3 className="mb-1 text-base font-bold text-slate-900">
                Apontamento por Período de Vigência Legal ({result.legal_period_metrics.length} período(s))
              </h3>
              <p className="mb-3 text-xs text-slate-500">
                Separação exata das horas trabalhadas em cada legislação vigente sem quebrar ou perder segundos na virada.
              </p>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {result.legal_period_metrics.map((lp, idx) => (
                  <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">
                        {lp.period_start.split('-').reverse().join('/')} a {lp.period_end.split('-').reverse().join('/')} ({lp.days_count} dias)
                      </span>
                      <span className="rounded bg-brand-100 px-2 py-0.5 font-semibold text-brand-800">
                        Teto {lp.weekly_cap_hours}h/sem · Divisor {lp.salary_divisor}
                      </span>
                    </div>
                    <div className="mb-3 rounded border border-brand-200 bg-white p-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-slate-600">
                          Teto legal do período ({lp.weekly_cap_hours}h × {lp.days_count}d ÷ 7):
                        </span>
                        <strong className="text-sm text-brand-800">{lp.period_cap_formatted || '-'}</strong>
                      </div>
                      <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-slate-600">
                          Total legal apurado {lp.night_legal_formatted && lp.night_legal_formatted !== '0h00m' ? '(c/ ficta 8/7)' : ''}:
                        </span>
                        <strong className="text-sm text-slate-900">
                          {lp.legal_work_formatted || lp.work_formatted}
                        </strong>
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-slate-700">
                      <div>Horas diurnas: <strong>{lp.normal_formatted}</strong></div>
                      <div>
                        Noturnas (ficta 8/7):{' '}
                        <strong>{lp.night_legal_formatted || `${lp.night_equivalent_hours}h`}</strong>{' '}
                        <span className="text-slate-500">(fís. {lp.night_physical_formatted})</span>
                      </div>
                      <div>Horas físicas totais: <strong>{lp.work_formatted}</strong></div>
                      <div>Média semanal (c/ ficta): <strong>{lp.avg_weekly_formatted}</strong></div>
                      <div>Excedente vs. teto: <strong>{lp.overtime_estimated_formatted}</strong></div>
                      <div>Dias trab. / folga: <strong>{lp.work_days} / {lp.rest_days}</strong></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Monthly / Annual Acquisition Projection & Reconciliation */}
          {result.annual_reconciliation &&
            (result.panorama_mode === 'annual' || result.annual_reconciliation.periods_count > 1) && (
              <div className="rounded-xl border-2 border-emerald-200 bg-white p-6 shadow-md">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      Panorama Mês a Mês e Encontro de Contas ({result.annual_reconciliation.periods_count} período(s) aquisitivo(s))
                    </h3>
                    <p className="text-xs text-slate-500">
                      Comparativo mensal entre horas legais apuradas (c/ ficta 8/7) e teto legal, totalizando créditos, débitos e saldo final.
                    </p>
                  </div>
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-bold ${
                      result.annual_reconciliation.reconciliation_status === 'CREDITO_EXCEDENTE'
                        ? 'bg-rose-100 text-rose-800'
                        : result.annual_reconciliation.reconciliation_status === 'DEBITO_ABAIXO_TETO'
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-slate-100 text-slate-800'
                    }`}
                  >
                    {result.annual_reconciliation.reconciliation_status === 'CREDITO_EXCEDENTE'
                      ? `Saldo Positivo: +${result.annual_reconciliation.net_balance_formatted}`
                      : result.annual_reconciliation.reconciliation_status === 'DEBITO_ABAIXO_TETO'
                        ? `Saldo Negativo: ${result.annual_reconciliation.net_balance_formatted}`
                        : 'Encontro Zerado (0h00m)'}
                  </span>
                </div>

                {/* Encontro de Contas KPI Cards */}
                <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="text-[11px] text-slate-500">Teto Legal Total ({result.annual_reconciliation.total_days}d)</div>
                    <div className="text-base font-bold text-slate-900">
                      {result.annual_reconciliation.total_cap_formatted}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="text-[11px] text-slate-500">Total Legal Apurado (c/ Ficta)</div>
                    <div className="text-base font-bold text-slate-900">
                      {result.annual_reconciliation.total_legal_work_formatted}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Físicas: {result.annual_reconciliation.total_work_formatted}
                    </div>
                  </div>
                  <div className="rounded-lg border border-rose-200 bg-rose-50 p-3">
                    <div className="text-[11px] font-semibold text-rose-700">Horas Positivas (Excedente)</div>
                    <div className="text-base font-bold text-rose-800">
                      +{result.annual_reconciliation.total_positive_formatted}
                    </div>
                  </div>
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                    <div className="text-[11px] font-semibold text-emerald-700">Horas Negativas (Abaixo do Teto)</div>
                    <div className="text-base font-bold text-emerald-800">
                      -{result.annual_reconciliation.total_negative_formatted}
                    </div>
                  </div>
                  <div className="rounded-lg border border-brand-200 bg-brand-50 p-3">
                    <div className="text-[11px] font-semibold text-brand-700">Encontro de Contas (Saldo)</div>
                    <div className="text-base font-bold text-brand-900">
                      {result.annual_reconciliation.net_balance_seconds > 0
                        ? `+${result.annual_reconciliation.net_balance_formatted}`
                        : result.annual_reconciliation.net_balance_formatted}
                    </div>
                  </div>
                </div>

                {/* Month-by-month breakdown table */}
                <div className="overflow-x-auto rounded-lg border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                      <tr>
                        <th className="px-3 py-2">#</th>
                        <th className="px-3 py-2">Período Aquisitivo</th>
                        <th className="px-3 py-2">Dias (T/F)</th>
                        <th className="px-3 py-2">Regra</th>
                        <th className="px-3 py-2 text-right">Teto Legal</th>
                        <th className="px-3 py-2 text-right">Diurnas</th>
                        <th className="px-3 py-2 text-right">Not. (Ficta)</th>
                        <th className="px-3 py-2 text-right">Total Legal</th>
                        <th className="px-3 py-2 text-right">Média Sem.</th>
                        <th className="px-3 py-2 text-right">Saldo (+/-)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {result.annual_reconciliation.periods.map((p) => (
                        <tr key={p.index} className="hover:bg-slate-50">
                          <td className="px-3 py-2 font-semibold text-slate-500">{p.index}</td>
                          <td className="px-3 py-2 font-medium text-slate-900">{p.label}</td>
                          <td className="px-3 py-2 text-slate-600">
                            {p.days_count}d ({p.work_days}/{p.rest_days})
                          </td>
                          <td className="px-3 py-2">
                            <span className="rounded bg-brand-50 px-1.5 py-0.5 font-medium text-brand-800">
                              {p.weekly_cap_label}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-right font-medium text-slate-700">
                            {p.period_cap_formatted}
                          </td>
                          <td className="px-3 py-2 text-right text-slate-600">{p.normal_formatted}</td>
                          <td className="px-3 py-2 text-right text-slate-600">{p.night_legal_formatted}</td>
                          <td className="px-3 py-2 text-right font-semibold text-slate-900">
                            {p.legal_work_formatted}
                          </td>
                          <td className="px-3 py-2 text-right text-slate-600">{p.avg_weekly_formatted}</td>
                          <td className="px-3 py-2 text-right font-bold">
                            {p.balance_seconds > 0 ? (
                              <span className="text-rose-700">+{p.balance_formatted}</span>
                            ) : p.balance_seconds < 0 ? (
                              <span className="text-emerald-700">{p.balance_formatted}</span>
                            ) : (
                              <span className="text-slate-500">0h00m</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot className="bg-slate-100 font-bold text-slate-900">
                      <tr>
                        <td className="px-3 py-2.5" colSpan={2}>
                          Total / Encontro de Contas ({result.annual_reconciliation.periods_count} períodos)
                        </td>
                        <td className="px-3 py-2.5">
                          {result.annual_reconciliation.total_days}d ({result.annual_reconciliation.total_work_days}/
                          {result.annual_reconciliation.total_rest_days})
                        </td>
                        <td className="px-3 py-2.5">—</td>
                        <td className="px-3 py-2.5 text-right">{result.annual_reconciliation.total_cap_formatted}</td>
                        <td className="px-3 py-2.5 text-right">{result.annual_reconciliation.total_normal_formatted}</td>
                        <td className="px-3 py-2.5 text-right">
                          {result.annual_reconciliation.total_night_legal_formatted}
                        </td>
                        <td className="px-3 py-2.5 text-right">
                          {result.annual_reconciliation.total_legal_work_formatted}
                        </td>
                        <td className="px-3 py-2.5 text-right">—</td>
                        <td className="px-3 py-2.5 text-right">
                          {result.annual_reconciliation.net_balance_seconds > 0 ? (
                            <span className="text-rose-700">
                              +{result.annual_reconciliation.net_balance_formatted}
                            </span>
                          ) : result.annual_reconciliation.net_balance_seconds < 0 ? (
                            <span className="text-emerald-700">
                              {result.annual_reconciliation.net_balance_formatted}
                            </span>
                          ) : (
                            <span>0h00m</span>
                          )}
                        </td>
                      </tr>
                    </tfoot>
                  </table>
                </div>
              </div>
            )}

          {/* Findings (Grouped by Motif) */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-semibold text-slate-900">
              Irregularidades e Evidências ({result.findings.length} ocorrência(s) em{' '}
              {groupFindingsByMotif(result.findings).length} motivo(s))
            </h3>
            {result.findings.length === 0 ? (
              <p className="text-sm text-emerald-700">
                Nenhuma irregularidade encontrada no perfil normativo selecionado.
              </p>
            ) : (
              <div className="space-y-3">
                {groupFindingsByMotif(result.findings).map((grp) => {
                  const f = grp.sample
                  return (
                    <div key={grp.key} className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs">
                      <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-slate-900">
                            {f.rule_code} (v{f.rule_version}) — {f.legal_basis}
                          </span>
                          <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[11px] font-bold text-slate-800">
                            {grp.count} {grp.count === 1 ? 'ocorrência' : 'ocorrências'}
                          </span>
                        </div>
                        <StatusBadge status={f.status_impact} />
                      </div>
                      <p className="mb-1.5 text-sm font-medium text-slate-800">{f.message}</p>
                      <div className="flex flex-wrap gap-4 text-slate-600">
                        <span>Limite: <strong>{f.limit_value}</strong></span>
                        <span>Observado: <strong>{f.observed_value}</strong></span>
                        <span>Diferença: <strong>{f.difference_value}</strong></span>
                        {grp.dates.length > 0 && (
                          <span>
                            Datas:{' '}
                            <strong>
                              {grp.dates.length <= 3
                                ? grp.dates.join(', ')
                                : `${grp.dates[0]} até ${grp.dates[grp.dates.length - 1]}`}
                            </strong>
                          </span>
                        )}
                      </div>
                      {f.suggestion && (
                        <div className="mt-2 rounded bg-white px-2.5 py-1.5 text-slate-700">
                          <strong>Sugestão:</strong> {f.suggestion}
                        </div>
                      )}
                      <div className="mt-2.5 flex flex-wrap gap-2 print:hidden">
                        {f.rule_code === 'RN036B' && (
                          <button
                            type="button"
                            onClick={() => applyFindingFix('RN036B')}
                            disabled={simulateMutation.isPending}
                            className="inline-flex items-center gap-1 rounded-md bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                          >
                            ✓ Marcar ACT/CCT válido e revalidar
                          </button>
                        )}
                        {f.rule_code === 'RN007' && (
                          <button
                            type="button"
                            onClick={() => applyFindingFix('RN007')}
                            disabled={simulateMutation.isPending}
                            className="inline-flex items-center gap-1 rounded-md bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                          >
                            ✓ Aplicar intervalo de 1h e revalidar
                          </button>
                        )}
                        {(f.rule_code === 'RN003' || f.rule_code === 'RN004' || f.rule_code === 'RN036C') && (
                          <button
                            type="button"
                            onClick={() => applyFindingFix(f.rule_code)}
                            disabled={simulateMutation.isPending}
                            className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            ✓ Autorizar compensação / horas extras e revalidar
                          </button>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* Calendar (excluded from PDF print) */}
          <div className="print:hidden">
            <ScheduleCalendar days={result.calendar} findings={result.findings} />
          </div>
        </div>
      )}

      {/* Saved Calculations Grid (also accessible at bottom of editor) */}
      {renderSavedCalculationsGrid()}

      {/* Fine-grained Cycle Grid (Secondary / Collapsible at Bottom, excluded from PDF) */}
      <details className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm print:hidden">
        <summary className="cursor-pointer select-none text-sm font-semibold text-slate-900">
          Grade do Ciclo ({model.cycle_days.length} dias) — Ajuste individual avançado
        </summary>
        <div className="mt-4">
          <div className="mb-4 flex items-center justify-between">
            <p className="text-xs text-slate-500">Ajuste dias específicos individualmente se necessário.</p>
            <button
              type="button"
              onClick={() =>
                setModel((prev) => ({
                  ...prev,
                  cycle_days: [
                    ...prev.cycle_days,
                    { index: prev.cycle_days.length, day_type: 'REST_WEEKLY', events: [] },
                  ],
                }))
              }
              className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" /> Adicionar Dia
            </button>
          </div>

          <div className="space-y-2.5">
            {model.cycle_days.map((cd, idx) => {
              const ev = cd.events[0]
              const isWork = cd.day_type === 'WORK' && Boolean(ev)
              const br = ev?.breaks[0]
              return (
                <div
                  key={idx}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div className="flex items-center gap-2.5">
                    <span className="w-14 font-bold text-slate-700">Dia {idx + 1}</span>
                    <select
                      value={isWork ? 'WORK' : 'REST'}
                      onChange={(e) => toggleDayWork(idx, e.target.value === 'WORK')}
                      className="rounded border border-slate-300 bg-white px-2 py-1 font-medium"
                    >
                      <option value="WORK">Trabalho</option>
                      <option value="REST">Folga / Repouso</option>
                    </select>
                  </div>

                  {isWork && ev ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="time"
                        value={ev.start}
                        onChange={(e) =>
                          updateCycleDay(idx, { events: [{ ...ev, start: e.target.value }] })
                        }
                        className="rounded border border-slate-300 bg-white px-1.5 py-1"
                      />
                      <span>às</span>
                      <input
                        type="time"
                        value={ev.end}
                        onChange={(e) =>
                          updateCycleDay(idx, { events: [{ ...ev, end: e.target.value }] })
                        }
                        className="rounded border border-slate-300 bg-white px-1.5 py-1"
                      />
                      {ev.end_day_offset === 1 && <span className="font-semibold text-slate-600">(+1)</span>}
                      {br && (
                        <span className="text-slate-500">
                          | Int: {br.start}–{br.end}
                        </span>
                      )}
                    </div>
                  ) : (
                    <span className="text-slate-500">Sem turno alocado</span>
                  )}

                  {model.cycle_days.length > 1 && (
                    <button
                      type="button"
                      title="Remover dia"
                      onClick={() =>
                        setModel((prev) => ({
                          ...prev,
                          cycle_days: prev.cycle_days
                            .filter((_, i) => i !== idx)
                            .map((d, newIdx) => ({ ...d, index: newIdx })),
                        }))
                      }
                      className="text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </details>
    </div>
  )
}
