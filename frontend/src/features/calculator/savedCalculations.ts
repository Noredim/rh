import type { InlineModelInput, SimulationResult, ValidationStatus } from '@/types/api'
import type { ScalePresetType } from '@/features/calculator/GuidedShiftEditor'

const STORAGE_KEY = 'rh_saved_calculations_v1'
const DRAFT_KEY = 'rh_calculator_draft_v1'

export interface CalculatorSnapshot {
  scaleType: ScalePresetType
  shiftStart: string
  shiftEnd: string
  shiftEndOffset: number
  breakStart: string
  breakEnd: string
  model: InlineModelInput
  periodStart: string
  periodEnd: string
  panoramaMode: 'monthly' | 'annual'
  result: SimulationResult | null
}

export interface CalculatorDraft extends CalculatorSnapshot {
  editingId: string | null
  viewMode?: 'list' | 'editor'
  updatedAt: string
}

export interface ReconciliationSummary {
  periods_count: number
  total_days: number
  total_cap_seconds: number
  total_cap_formatted: string
  total_legal_work_formatted?: string
  total_work_formatted?: string
  total_positive_seconds: number
  total_positive_formatted: string
  total_negative_seconds: number
  total_negative_formatted: string
  net_balance_seconds: number
  net_balance_formatted: string
  reconciliation_status: 'CREDITO_EXCEDENTE' | 'DEBITO_ABAIXO_TETO' | 'EQUILIBRADO'
}

export interface ShiftSummary {
  start: string
  end: string
  end_day_offset: number
  break_start?: string
  break_end?: string
}

export interface LocalSavedCalculation {
  id: string
  calculation_name: string
  status: ValidationStatus
  period_start: string
  period_end: string
  legal_profile_code: string
  totals: SimulationResult['totals']
  reconciliation?: ReconciliationSummary
  shift_summary?: ShiftSummary
  findings: Array<{
    rule_code: string
    message: string
    status_impact: ValidationStatus
    suggestion?: string
    legal_basis?: string
  }>
  created_at: string
  updated_at?: string
  snapshot?: CalculatorSnapshot
}

export function loadLocalCalculations(): LocalSavedCalculation[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function upsertLocalCalculation(entry: LocalSavedCalculation): LocalSavedCalculation[] {
  const existing = loadLocalCalculations()
  const idx = existing.findIndex((item) => item.id === entry.id)
  const updated =
    idx >= 0
      ? existing.map((item) => (item.id === entry.id ? entry : item))
      : [entry, ...existing].slice(0, 30)
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(updated))
  } catch {
    // ignore storage quota errors
  }
  return updated
}

export function deleteLocalCalculation(id: string): LocalSavedCalculation[] {
  const updated = loadLocalCalculations().filter((item) => item.id !== id)
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(updated))
  } catch {
    // ignore
  }
  return updated
}

export function loadCalculatorDraft(): CalculatorDraft | null {
  try {
    const raw = window.localStorage.getItem(DRAFT_KEY)
    if (!raw) return null
    return JSON.parse(raw) as CalculatorDraft
  } catch {
    return null
  }
}

export function saveCalculatorDraft(draft: CalculatorDraft): void {
  try {
    window.localStorage.setItem(DRAFT_KEY, JSON.stringify(draft))
  } catch {
    // ignore
  }
}

export function clearCalculatorDraft(): void {
  try {
    window.localStorage.removeItem(DRAFT_KEY)
  } catch {
    // ignore
  }
}
