export type ValidationStatus =
  | 'VÁLIDO NO PERFIL'
  | 'CONDICIONAL'
  | 'INVÁLIDO'
  | 'INCONCLUSIVO'

export interface BreakInput {
  start: string
  end: string
  start_day_offset: number
  end_day_offset: number
  paid: boolean
}

export interface ShiftEventInput {
  type: 'WORK' | 'REST_WEEKLY' | 'REST_CYCLE' | 'COMPENSATORY' | 'HOLIDAY' | 'ABSENCE'
  start: string
  end: string
  end_day_offset: number
  breaks: BreakInput[]
  notes?: string
}

export interface CycleDayInput {
  index: number
  day_type: string
  events: ShiftEventInput[]
}

export interface InlineModelInput {
  name: string
  cycle_type: string
  anchor_date: string
  timezone: string
  legal_profile_code: string
  contractual_weekly_minutes: number | null
  post_transition_weekly_minutes?: number | null
  allow_overtime: boolean
  has_collective_agreement: boolean
  sunday_policy: string
  strict_5x2: boolean
  transition_policy_homologated: boolean
  compensatory_rest_regime: boolean
  cycle_days: CycleDayInput[]
}

export interface FindingItem {
  rule_code: string
  rule_version: string
  legal_basis: string
  occurrence_date: string | null
  limit_value: string
  observed_value: string
  difference_value: string
  severity: string
  status_impact: ValidationStatus
  message: string
  suggestion: string
}

export interface CalendarShiftItem {
  shift_id: string
  start_local: string
  end_local: string
  crosses_midnight: boolean
  is_night_shift: boolean
  effective_hours: number
  break_minutes: number
  rest_before_hours: number | null
}

export interface CalendarDayItem {
  date: string
  weekday: number
  day_type: string
  is_sunday: boolean
  is_holiday: boolean
  has_work: boolean
  effective_work_hours: number
  night_physical_hours: number
  shifts: CalendarShiftItem[]
}

export interface SimulationResult {
  status: ValidationStatus
  ruleset_version: string
  legal_profile_code: string
  input_hash: string
  totals: {
    total_work_hours: number
    total_work_formatted: string
    total_legal_work_formatted?: string
    total_night_physical_hours: number
    total_night_legal_formatted?: string
    total_night_physical_formatted?: string
    total_night_equivalent_hours: number
    total_overtime_estimated_hours: number
    total_rest_days: number
    total_work_days: number
    min_inter_shift_rest_hours: number | null
    min_inter_shift_rest_formatted: string | null
    max_consecutive_work_days: number
    sundays_worked: number
    sundays_rested: number
  }
  findings: FindingItem[]
  weekly_metrics: Array<{
    week_start: string
    week_end: string
    work_hours: number
    work_formatted: string
    rest_days: number
    weekly_cap_hours: number
    overtime_hours: number
  }>
  monthly_metrics: Array<{
    year: number
    month: number
    days_in_month: number
    work_hours: number
    work_formatted: string
    night_equivalent_hours: number
    rest_days: number
    sundays_worked: number
    sundays_rested: number
    avg_weekly_formatted: string
  }>
  legal_period_metrics?: Array<{
    phase_code: string
    period_start: string
    period_end: string
    days_count: number
    work_days: number
    rest_days: number
    work_hours: number
    work_formatted: string
    legal_work_formatted?: string
    normal_formatted: string
    night_physical_formatted: string
    night_legal_formatted?: string
    night_equivalent_hours: number
    weekly_cap_hours: number
    period_cap_formatted?: string
    salary_divisor: number
    avg_weekly_formatted: string
    overtime_estimated_formatted: string
  }>
  calendar: CalendarDayItem[]
  panorama_mode?: 'monthly' | 'annual'
  effective_period_end?: string
  annual_reconciliation?: {
    periods_count: number
    total_days: number
    total_work_days: number
    total_rest_days: number
    total_cap_seconds?: number
    total_cap_formatted: string
    total_work_formatted: string
    total_legal_work_formatted: string
    total_normal_formatted: string
    total_night_physical_formatted: string
    total_night_legal_formatted: string
    total_positive_seconds?: number
    total_positive_formatted: string
    total_negative_seconds?: number
    total_negative_formatted: string
    net_balance_seconds: number
    net_balance_formatted: string
    reconciliation_status: 'CREDITO_EXCEDENTE' | 'DEBITO_ABAIXO_TETO' | 'EQUILIBRADO'
    periods: Array<{
      index: number
      label: string
      period_start: string
      period_end: string
      days_count: number
      work_days: number
      rest_days: number
      work_formatted: string
      normal_formatted: string
      night_physical_formatted: string
      night_legal_formatted: string
      legal_work_formatted: string
      period_cap_formatted: string
      balance_seconds: number
      balance_formatted: string
      positive_formatted: string
      negative_formatted: string
      avg_weekly_formatted: string
      weekly_cap_label: string
    }>
  }
  assumptions: string[]
}

export interface TenantSummary {
  id: string
  slug: string
  trade_name: string
  status: string
}
