import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, FileDown, GitCompare } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'
import { StatusBadge } from '@/components/StatusBadge'
import { loadLocalCalculations, type ReconciliationSummary, type ShiftSummary } from '@/features/calculator/savedCalculations'
import type { ValidationStatus } from '@/types/api'

interface SavedRunItem {
  id: string
  calculation_name: string
  status: ValidationStatus
  period_start: string
  period_end: string
  legal_profile_code: string
  created_at: string
}

interface CompareFindingItem {
  rule_code: string
  message: string
  status_impact: ValidationStatus
  suggestion?: string
  legal_basis?: string
}

const FALLBACK_SUGGESTIONS: Record<string, string> = {
  RN036B: 'Anexar ou marcar instrumento coletivo (ACT/CCT) válido autorizando a escala 12x36.',
  RN007: 'Incluir intervalo intrajornada mínimo de 1h para jornadas superiores a 6h (art. 71 CLT).',
  RN036C:
    'Conceder 1 folga compensatória/folguista no mês de 31 dias, ampliar intervalo por ACT/CCT ou compensar/remunerar excedente.',
  RN003: 'Ajustar carga horária semanal para respeitar o teto legal ou autorizar horas extras/banco de horas.',
  RN004: 'Autorizar compensação via banco de horas ou horas extras conforme ACT/CCT.',
}

interface GroupedCompareFinding {
  key: string
  rule_code: string
  status_impact: ValidationStatus
  legal_basis?: string
  message: string
  suggestion?: string
  count: number
}

function groupCompareFindings(findings: CompareFindingItem[]): GroupedCompareFinding[] {
  const map = new Map<string, GroupedCompareFinding>()
  for (const f of findings) {
    const key = `${f.rule_code}|${f.status_impact}`
    const existing = map.get(key)
    if (existing) {
      existing.count += 1
    } else {
      map.set(key, {
        key,
        rule_code: f.rule_code,
        status_impact: f.status_impact,
        legal_basis: f.legal_basis,
        message: f.message,
        suggestion: f.suggestion || FALLBACK_SUGGESTIONS[f.rule_code],
        count: 1,
      })
    }
  }
  return Array.from(map.values())
}

interface CompareResponse {
  run_a: {
    id: string
    calculation_name: string
    status: ValidationStatus
    period_start: string
    period_end: string
    legal_profile_code: string
    totals: Record<string, string | number | null>
    reconciliation?: ReconciliationSummary | null
    shift_summary?: ShiftSummary | null
    findings_count: number
    findings: CompareFindingItem[]
  }
  run_b: {
    id: string
    calculation_name: string
    status: ValidationStatus
    period_start: string
    period_end: string
    legal_profile_code: string
    totals: Record<string, string | number | null>
    reconciliation?: ReconciliationSummary | null
    shift_summary?: ShiftSummary | null
    findings_count: number
    findings: CompareFindingItem[]
  }
  diff: {
    work_hours_diff: number
    legal_work_hours_diff: number
    night_equivalent_hours_diff: number
    overtime_hours_diff: number
    work_days_diff: number
    rest_days_diff: number
    max_consecutive_days_diff: number
    sundays_worked_diff: number
    findings_count_diff: number
    cap_diff_seconds?: number
    cap_diff_formatted?: string
    positive_diff_seconds?: number
    positive_diff_formatted?: string
    negative_diff_seconds?: number
    negative_diff_formatted?: string
    net_balance_diff_seconds?: number
    net_balance_diff_formatted?: string
  }
}

function formatSecondsHms(seconds: number): string {
  const sign = seconds < 0 ? '-' : seconds > 0 ? '+' : ''
  const s = Math.abs(Math.round(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const rem = s % 60
  if (rem) {
    return `${sign}${h}h${String(m).padStart(2, '0')}m${String(rem).padStart(2, '0')}s`
  }
  return `${sign}${h}h${String(m).padStart(2, '0')}m`
}

function fmtDateBr(iso: string): string {
  const parts = iso.split('-')
  return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : iso
}

function fmtShiftSummary(s?: ShiftSummary | null): string | null {
  if (!s || !s.start || !s.end) return null
  const br = s.break_start && s.break_end ? `${s.break_start}–${s.break_end}` : 'Sem intervalo'
  const out = `${s.end}${s.end_day_offset === 1 ? ' (+1)' : ''}`
  return `Ent.: ${s.start} · Int.: ${br} · Saída: ${out}`
}

function fmtDiff(val: number, unit: string): string {
  const sign = val > 0 ? '+' : ''
  return `${sign}${val}${unit}`
}

export function ComparisonReportPage() {
  const { activeTenant } = useAuth()
  const [runA, setRunA] = useState('')
  const [runB, setRunB] = useState('')

  const localRuns = loadLocalCalculations()

  const { data: apiRuns = [] } = useQuery({
    queryKey: ['validation-runs', activeTenant?.id],
    queryFn: () => apiFetch<SavedRunItem[]>('/validations'),
    enabled: Boolean(activeTenant),
  })

  const runs: SavedRunItem[] = activeTenant
    ? apiRuns
    : localRuns.map((r) => ({
        id: r.id,
        calculation_name: r.calculation_name,
        status: r.status,
        period_start: r.period_start,
        period_end: r.period_end,
        legal_profile_code: r.legal_profile_code,
        created_at: r.created_at,
      }))

  const { data: apiComp, isFetching } = useQuery({
    queryKey: ['validation-compare', runA, runB],
    queryFn: () => apiFetch<CompareResponse>(`/validations/compare?run_a=${runA}&run_b=${runB}`),
    enabled: Boolean(activeTenant && runA && runB),
  })

  const localComp: CompareResponse | undefined = (() => {
    if (activeTenant || !runA || !runB) return undefined
    const a = localRuns.find((r) => r.id === runA)
    const b = localRuns.find((r) => r.id === runB)
    if (!a || !b) return undefined
    const num = (v: unknown) => (typeof v === 'number' ? v : 0)
    const round2 = (v: number) => Math.round(v * 100) / 100
    const legalA = (a.totals as Record<string, unknown>).total_legal_work_hours ?? a.totals.total_work_hours
    const legalB = (b.totals as Record<string, unknown>).total_legal_work_hours ?? b.totals.total_work_hours
    const recA: ReconciliationSummary | null =
      a.reconciliation ?? a.snapshot?.result?.annual_reconciliation
        ? {
            periods_count: (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.periods_count,
            total_days: (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_days,
            total_cap_seconds: (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_cap_seconds ?? 0,
            total_cap_formatted: (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_cap_formatted,
            total_positive_seconds:
              (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_positive_seconds ?? 0,
            total_positive_formatted:
              (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_positive_formatted,
            total_negative_seconds:
              (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_negative_seconds ?? 0,
            total_negative_formatted:
              (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.total_negative_formatted,
            net_balance_seconds: (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.net_balance_seconds,
            net_balance_formatted:
              (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.net_balance_formatted,
            reconciliation_status:
              (a.reconciliation ?? a.snapshot?.result?.annual_reconciliation)!.reconciliation_status,
          }
        : null
    const recB: ReconciliationSummary | null =
      b.reconciliation ?? b.snapshot?.result?.annual_reconciliation
        ? {
            periods_count: (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.periods_count,
            total_days: (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_days,
            total_cap_seconds: (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_cap_seconds ?? 0,
            total_cap_formatted: (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_cap_formatted,
            total_positive_seconds:
              (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_positive_seconds ?? 0,
            total_positive_formatted:
              (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_positive_formatted,
            total_negative_seconds:
              (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_negative_seconds ?? 0,
            total_negative_formatted:
              (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.total_negative_formatted,
            net_balance_seconds: (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.net_balance_seconds,
            net_balance_formatted:
              (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.net_balance_formatted,
            reconciliation_status:
              (b.reconciliation ?? b.snapshot?.result?.annual_reconciliation)!.reconciliation_status,
          }
        : null
    const capDiffSec = (recB?.total_cap_seconds ?? 0) - (recA?.total_cap_seconds ?? 0)
    const posDiffSec = (recB?.total_positive_seconds ?? 0) - (recA?.total_positive_seconds ?? 0)
    const negDiffSec = (recB?.total_negative_seconds ?? 0) - (recA?.total_negative_seconds ?? 0)
    const netDiffSec = (recB?.net_balance_seconds ?? 0) - (recA?.net_balance_seconds ?? 0)
    const shiftA: ShiftSummary | null =
      a.shift_summary ??
      (a.snapshot
        ? {
            start: a.snapshot.shiftStart,
            end: a.snapshot.shiftEnd,
            end_day_offset: a.snapshot.shiftEndOffset,
            break_start: a.snapshot.breakStart,
            break_end: a.snapshot.breakEnd,
          }
        : null)
    const shiftB: ShiftSummary | null =
      b.shift_summary ??
      (b.snapshot
        ? {
            start: b.snapshot.shiftStart,
            end: b.snapshot.shiftEnd,
            end_day_offset: b.snapshot.shiftEndOffset,
            break_start: b.snapshot.breakStart,
            break_end: b.snapshot.breakEnd,
          }
        : null)
    return {
      run_a: {
        id: a.id,
        calculation_name: a.calculation_name,
        status: a.status,
        period_start: a.period_start,
        period_end: a.period_end,
        legal_profile_code: a.legal_profile_code,
        totals: a.totals as unknown as Record<string, string | number | null>,
        reconciliation: recA,
        shift_summary: shiftA,
        findings_count: a.findings.length,
        findings: a.findings,
      },
      run_b: {
        id: b.id,
        calculation_name: b.calculation_name,
        status: b.status,
        period_start: b.period_start,
        period_end: b.period_end,
        legal_profile_code: b.legal_profile_code,
        totals: b.totals as unknown as Record<string, string | number | null>,
        reconciliation: recB,
        shift_summary: shiftB,
        findings_count: b.findings.length,
        findings: b.findings,
      },
      diff: {
        work_hours_diff: round2(num(b.totals.total_work_hours) - num(a.totals.total_work_hours)),
        legal_work_hours_diff: round2(num(legalB) - num(legalA)),
        night_equivalent_hours_diff: round2(
          num(b.totals.total_night_equivalent_hours) - num(a.totals.total_night_equivalent_hours),
        ),
        overtime_hours_diff: round2(
          num(b.totals.total_overtime_estimated_hours) - num(a.totals.total_overtime_estimated_hours),
        ),
        work_days_diff: num(b.totals.total_work_days) - num(a.totals.total_work_days),
        rest_days_diff: num(b.totals.total_rest_days) - num(a.totals.total_rest_days),
        max_consecutive_days_diff:
          num(b.totals.max_consecutive_work_days) - num(a.totals.max_consecutive_work_days),
        sundays_worked_diff: num(b.totals.sundays_worked) - num(a.totals.sundays_worked),
        findings_count_diff: b.findings.length - a.findings.length,
        cap_diff_seconds: capDiffSec,
        cap_diff_formatted: formatSecondsHms(capDiffSec),
        positive_diff_seconds: posDiffSec,
        positive_diff_formatted: formatSecondsHms(posDiffSec),
        negative_diff_seconds: negDiffSec,
        negative_diff_formatted: formatSecondsHms(negDiffSec),
        net_balance_diff_seconds: netDiffSec,
        net_balance_diff_formatted: formatSecondsHms(netDiffSec),
      },
    }
  })()

  const comp = activeTenant ? apiComp : localComp

  const exportCsv = () => {
    if (!comp) return
    const rows = [
      ['Indicador', comp.run_a.calculation_name, comp.run_b.calculation_name, 'Diferenca (B - A)'],
      [
        'Horário do Turno',
        fmtShiftSummary(comp.run_a.shift_summary) ?? '-',
        fmtShiftSummary(comp.run_b.shift_summary) ?? '-',
        '-',
      ],
      ['Status', comp.run_a.status, comp.run_b.status, '-'],
      [
        'Horas Fisicas (h)',
        String(comp.run_a.totals.total_work_hours ?? 0),
        String(comp.run_b.totals.total_work_hours ?? 0),
        fmtDiff(comp.diff.work_hours_diff, 'h'),
      ],
      [
        'Horas Legais c/ Ficta (h)',
        String(comp.run_a.totals.total_legal_work_hours ?? comp.run_a.totals.total_work_hours ?? 0),
        String(comp.run_b.totals.total_legal_work_hours ?? comp.run_b.totals.total_work_hours ?? 0),
        fmtDiff(comp.diff.legal_work_hours_diff, 'h'),
      ],
      [
        'Horas Noturnas Eq. (h)',
        String(comp.run_a.totals.total_night_equivalent_hours ?? 0),
        String(comp.run_b.totals.total_night_equivalent_hours ?? 0),
        fmtDiff(comp.diff.night_equivalent_hours_diff, 'h'),
      ],
      [
        'Horas Excedentes Est. (h)',
        String(comp.run_a.totals.total_overtime_estimated_hours ?? 0),
        String(comp.run_b.totals.total_overtime_estimated_hours ?? 0),
        fmtDiff(comp.diff.overtime_hours_diff, 'h'),
      ],
      [
        'Dias Trabalhados',
        String(comp.run_a.totals.total_work_days ?? 0),
        String(comp.run_b.totals.total_work_days ?? 0),
        fmtDiff(comp.diff.work_days_diff, 'd'),
      ],
      [
        'Irregularidades',
        String(comp.run_a.findings_count),
        String(comp.run_b.findings_count),
        fmtDiff(comp.diff.findings_count_diff, ''),
      ],
      ...(comp.run_a.reconciliation || comp.run_b.reconciliation
        ? [
            [
              'Teto Legal Total',
              comp.run_a.reconciliation?.total_cap_formatted ?? '-',
              comp.run_b.reconciliation?.total_cap_formatted ?? '-',
              comp.diff.cap_diff_formatted ?? '-',
            ],
            [
              'Horas Positivas (Excedente)',
              comp.run_a.reconciliation ? `+${comp.run_a.reconciliation.total_positive_formatted}` : '-',
              comp.run_b.reconciliation ? `+${comp.run_b.reconciliation.total_positive_formatted}` : '-',
              comp.diff.positive_diff_formatted ?? '-',
            ],
            [
              'Horas Negativas (Abaixo do Teto)',
              comp.run_a.reconciliation ? `-${comp.run_a.reconciliation.total_negative_formatted}` : '-',
              comp.run_b.reconciliation ? `-${comp.run_b.reconciliation.total_negative_formatted}` : '-',
              comp.diff.negative_diff_formatted ?? '-',
            ],
            [
              'Encontro de Contas (Saldo)',
              comp.run_a.reconciliation?.net_balance_formatted ?? '-',
              comp.run_b.reconciliation?.net_balance_formatted ?? '-',
              comp.diff.net_balance_diff_formatted ?? '-',
            ],
          ]
        : []),
    ]
    const csv = rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(',')).join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'relatorio-comparativo-escalas.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleExportPdf = () => {
    if (!comp) return
    const prevTitle = document.title
    document.title = `Comparativo_${comp.run_a.calculation_name}_vs_${comp.run_b.calculation_name}`.replace(/\s+/g, '_')
    window.print()
    document.title = prevTitle
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Relatório Comparativo de Cálculos</h1>
          <p className="text-sm text-slate-600">
            Confronte dois cálculos salvos na empresa para analisar diferenças de horas trabalhadas, fictas e excedentes.
          </p>
        </div>
        {comp && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleExportPdf}
              className="inline-flex items-center gap-1.5 rounded-lg border border-brand-300 bg-brand-50 px-4 py-2 text-xs font-semibold text-brand-800 hover:bg-brand-100"
            >
              <FileDown className="h-4 w-4" /> Gerar PDF
            </button>
            <button
              type="button"
              onClick={exportCsv}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-4 w-4" /> Exportar CSV
            </button>
          </div>
        )}
      </div>

      {comp && (
        <div className="hidden rounded-xl border border-slate-300 bg-white p-4 print:block">
          <div className="flex items-start justify-between border-b border-slate-200 pb-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">Relatório Comparativo de Cálculos de Escala</h2>
              <p className="text-xs text-slate-600">
                Base (A): <strong>{comp.run_a.calculation_name}</strong>
                {fmtShiftSummary(comp.run_a.shift_summary) && (
                  <span className="text-slate-500"> ({fmtShiftSummary(comp.run_a.shift_summary)})</span>
                )}{' '}
                vs Comparado (B): <strong>{comp.run_b.calculation_name}</strong>
                {fmtShiftSummary(comp.run_b.shift_summary) && (
                  <span className="text-slate-500"> ({fmtShiftSummary(comp.run_b.shift_summary)})</span>
                )}
              </p>
            </div>
            <div className="text-[11px] text-slate-500">Emitido em {new Date().toLocaleDateString('pt-BR')}</div>
          </div>
        </div>
      )}

      {/* Selectors */}
      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-2 print:hidden">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Cálculo A (Base)</label>
          <select
            value={runA}
            onChange={(e) => setRunA(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            <option value="">Selecione o cálculo A...</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.calculation_name} ({r.period_start} a {r.period_end}) — {r.status}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Cálculo B (Confronto)</label>
          <select
            value={runB}
            onChange={(e) => setRunB(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            <option value="">Selecione o cálculo B...</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.calculation_name} ({r.period_start} a {r.period_end}) — {r.status}
              </option>
            ))}
          </select>
        </div>
      </div>

      {runs.length < 2 && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900">
          Você precisa validar ao menos <strong>2 cálculos</strong> logado na Calculadora para confrontá-los aqui.
        </div>
      )}

      {isFetching && <div className="text-sm text-slate-500">Carregando comparativo...</div>}

      {comp && (
        <>
          <div className="break-inside-avoid rounded-xl border border-slate-200 bg-white p-5 shadow-sm print:p-4 print:shadow-none">
            <div className="mb-3 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <GitCompare className="h-4 w-4 text-brand-600" />
                <h2 className="text-sm font-bold text-slate-900">Quadro Comparativo (B − A)</h2>
              </div>
              <span className="text-[11px] text-slate-500">
                Valores negativos em verde (economia) · Positivos em vermelho (acréscimo)
              </span>
            </div>

            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full table-fixed text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-700">
                  <tr>
                    <th className="w-[24%] py-2.5 px-3 font-semibold align-bottom">Indicador</th>
                    <th className="w-[27%] py-2.5 px-3 align-bottom">
                      <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                        Cálculo A (Base)
                      </div>
                      <div className="truncate font-bold text-slate-900" title={comp.run_a.calculation_name}>
                        {comp.run_a.calculation_name}
                      </div>
                      {fmtShiftSummary(comp.run_a.shift_summary) && (
                        <div className="mt-0.5 text-[10px] font-normal text-slate-600">
                          {fmtShiftSummary(comp.run_a.shift_summary)}
                        </div>
                      )}
                    </th>
                    <th className="w-[27%] py-2.5 px-3 align-bottom">
                      <div className="text-[10px] font-semibold uppercase tracking-wide text-brand-700">
                        Cálculo B (Confronto)
                      </div>
                      <div className="truncate font-bold text-slate-900" title={comp.run_b.calculation_name}>
                        {comp.run_b.calculation_name}
                      </div>
                      {fmtShiftSummary(comp.run_b.shift_summary) && (
                        <div className="mt-0.5 text-[10px] font-normal text-slate-600">
                          {fmtShiftSummary(comp.run_b.shift_summary)}
                        </div>
                      )}
                    </th>
                    <th className="w-[22%] whitespace-nowrap py-2.5 px-3 text-right font-semibold align-bottom">
                      Diferença (B − A)
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Status Normativo</td>
                    <td className="py-2.5 px-3"><StatusBadge status={comp.run_a.status} /></td>
                    <td className="py-2.5 px-3"><StatusBadge status={comp.run_b.status} /></td>
                    <td className="py-2.5 px-3 text-right text-slate-400">—</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Período</td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-slate-700">
                      {fmtDateBr(comp.run_a.period_start)} a {fmtDateBr(comp.run_a.period_end)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-slate-700">
                      {fmtDateBr(comp.run_b.period_start)} a {fmtDateBr(comp.run_b.period_end)}
                    </td>
                    <td className="py-2.5 px-3 text-right text-slate-400">—</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Horas Trabalhadas Físicas</td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_a.totals.total_work_formatted || `${comp.run_a.totals.total_work_hours}h`)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_b.totals.total_work_formatted || `${comp.run_b.totals.total_work_hours}h`)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold text-slate-900">
                      {fmtDiff(comp.diff.work_hours_diff, 'h')}
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Horas Legais (c/ Ficta 8/7)</td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_a.totals.total_legal_work_formatted || comp.run_a.totals.total_work_formatted)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_b.totals.total_legal_work_formatted || comp.run_b.totals.total_work_formatted)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold text-brand-700">
                      {fmtDiff(comp.diff.legal_work_hours_diff, 'h')}
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Horas Noturnas (Ficta 8/7)</td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_a.totals.total_night_legal_formatted || `${comp.run_a.totals.total_night_equivalent_hours}h`)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_b.totals.total_night_legal_formatted || `${comp.run_b.totals.total_night_equivalent_hours}h`)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold">
                      {fmtDiff(comp.diff.night_equivalent_hours_diff, 'h')}
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Horas Excedentes Estimadas</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{String(comp.run_a.totals.total_overtime_estimated_hours ?? 0)}h</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{String(comp.run_b.totals.total_overtime_estimated_hours ?? 0)}h</td>
                    <td
                      className={`whitespace-nowrap py-2.5 px-3 text-right font-bold ${
                        comp.diff.overtime_hours_diff > 0
                          ? 'text-rose-700'
                          : comp.diff.overtime_hours_diff < 0
                            ? 'text-emerald-700'
                            : 'text-slate-600'
                      }`}
                    >
                      {fmtDiff(comp.diff.overtime_hours_diff, 'h')}
                    </td>
                  </tr>
                  {(comp.run_a.reconciliation || comp.run_b.reconciliation) && (
                    <>
                      <tr className="bg-slate-50/70">
                        <td className="py-2.5 px-3 font-semibold text-slate-800">Teto Legal Total</td>
                        <td className="whitespace-nowrap py-2.5 px-3 font-medium">
                          {comp.run_a.reconciliation?.total_cap_formatted ?? '—'}
                        </td>
                        <td className="whitespace-nowrap py-2.5 px-3 font-medium">
                          {comp.run_b.reconciliation?.total_cap_formatted ?? '—'}
                        </td>
                        <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold text-slate-800">
                          {comp.diff.cap_diff_formatted ?? '—'}
                        </td>
                      </tr>
                      <tr className="bg-rose-50/40">
                        <td className="py-2.5 px-3 font-semibold text-rose-800">Horas Positivas (Excedente)</td>
                        <td className="whitespace-nowrap py-2.5 px-3 font-semibold text-rose-700">
                          {comp.run_a.reconciliation ? `+${comp.run_a.reconciliation.total_positive_formatted}` : '—'}
                        </td>
                        <td className="whitespace-nowrap py-2.5 px-3 font-semibold text-rose-700">
                          {comp.run_b.reconciliation ? `+${comp.run_b.reconciliation.total_positive_formatted}` : '—'}
                        </td>
                        <td
                          className={`whitespace-nowrap py-2.5 px-3 text-right font-bold ${
                            (comp.diff.positive_diff_seconds ?? 0) > 0
                              ? 'text-rose-700'
                              : (comp.diff.positive_diff_seconds ?? 0) < 0
                                ? 'text-emerald-700'
                                : 'text-slate-600'
                          }`}
                        >
                          {comp.diff.positive_diff_formatted ?? '—'}
                        </td>
                      </tr>
                      <tr className="bg-emerald-50/40">
                        <td className="py-2.5 px-3 font-semibold text-emerald-800">Horas Negativas (Abaixo do Teto)</td>
                        <td className="whitespace-nowrap py-2.5 px-3 font-semibold text-emerald-700">
                          {comp.run_a.reconciliation ? `-${comp.run_a.reconciliation.total_negative_formatted}` : '—'}
                        </td>
                        <td className="whitespace-nowrap py-2.5 px-3 font-semibold text-emerald-700">
                          {comp.run_b.reconciliation ? `-${comp.run_b.reconciliation.total_negative_formatted}` : '—'}
                        </td>
                        <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold text-emerald-700">
                          {comp.diff.negative_diff_formatted ?? '—'}
                        </td>
                      </tr>
                      <tr className="bg-brand-50/50">
                        <td className="py-2.5 px-3 font-bold text-brand-900">Encontro de Contas (Saldo)</td>
                        <td
                          className={`whitespace-nowrap py-2.5 px-3 font-bold ${
                            (comp.run_a.reconciliation?.net_balance_seconds ?? 0) > 0
                              ? 'text-rose-700'
                              : (comp.run_a.reconciliation?.net_balance_seconds ?? 0) < 0
                                ? 'text-emerald-700'
                                : 'text-slate-800'
                          }`}
                        >
                          {comp.run_a.reconciliation
                            ? `${comp.run_a.reconciliation.net_balance_seconds > 0 ? '+' : ''}${comp.run_a.reconciliation.net_balance_formatted}`
                            : '—'}
                        </td>
                        <td
                          className={`whitespace-nowrap py-2.5 px-3 font-bold ${
                            (comp.run_b.reconciliation?.net_balance_seconds ?? 0) > 0
                              ? 'text-rose-700'
                              : (comp.run_b.reconciliation?.net_balance_seconds ?? 0) < 0
                                ? 'text-emerald-700'
                                : 'text-slate-800'
                          }`}
                        >
                          {comp.run_b.reconciliation
                            ? `${comp.run_b.reconciliation.net_balance_seconds > 0 ? '+' : ''}${comp.run_b.reconciliation.net_balance_formatted}`
                            : '—'}
                        </td>
                        <td
                          className={`whitespace-nowrap py-2.5 px-3 text-right font-bold ${
                            (comp.diff.net_balance_diff_seconds ?? 0) > 0
                              ? 'text-rose-700'
                              : (comp.diff.net_balance_diff_seconds ?? 0) < 0
                                ? 'text-emerald-700'
                                : 'text-slate-600'
                          }`}
                        >
                          {comp.diff.net_balance_diff_formatted ?? '—'}
                        </td>
                      </tr>
                    </>
                  )}
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Dias Trabalhados / Folgas</td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_a.totals.total_work_days)} / {String(comp.run_a.totals.total_rest_days)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3">
                      {String(comp.run_b.totals.total_work_days)} / {String(comp.run_b.totals.total_rest_days)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold">
                      {fmtDiff(comp.diff.work_days_diff, 'd')} / {fmtDiff(comp.diff.rest_days_diff, 'd')}
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Sequência Máxima</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{String(comp.run_a.totals.max_consecutive_work_days)} dias</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{String(comp.run_b.totals.max_consecutive_work_days)} dias</td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold">{fmtDiff(comp.diff.max_consecutive_days_diff, 'd')}</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Domingos Trabalhados</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{String(comp.run_a.totals.sundays_worked)}</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{String(comp.run_b.totals.sundays_worked)}</td>
                    <td className="whitespace-nowrap py-2.5 px-3 text-right font-bold">{fmtDiff(comp.diff.sundays_worked_diff, '')}</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">Irregularidades</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{comp.run_a.findings_count}</td>
                    <td className="whitespace-nowrap py-2.5 px-3">{comp.run_b.findings_count}</td>
                    <td
                      className={`whitespace-nowrap py-2.5 px-3 text-right font-bold ${
                        comp.diff.findings_count_diff > 0
                          ? 'text-rose-700'
                          : comp.diff.findings_count_diff < 0
                            ? 'text-emerald-700'
                            : 'text-slate-600'
                      }`}
                    >
                      {fmtDiff(comp.diff.findings_count_diff, '')}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 print:grid-cols-2">
            {[
              {
                badge: 'A',
                title: comp.run_a.calculation_name,
                count: comp.run_a.findings_count,
                list: comp.run_a.findings,
              },
              {
                badge: 'B',
                title: comp.run_b.calculation_name,
                count: comp.run_b.findings_count,
                list: comp.run_b.findings,
              },
            ].map((panel, pIdx) => {
              const grouped = groupCompareFindings(panel.list)
              return (
                <div
                  key={pIdx}
                  className="break-inside-avoid rounded-xl border border-slate-200 bg-white p-4 text-xs shadow-sm print:p-3 print:shadow-none"
                >
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-slate-800 text-[10px] font-bold text-white">
                        {panel.badge}
                      </span>
                      <span className="truncate font-bold text-slate-900" title={panel.title}>
                        {panel.title}
                      </span>
                    </div>
                    <span className="shrink-0 text-[11px] font-medium text-slate-500">
                      {panel.count} ocorr. · {grouped.length} regra(s)
                    </span>
                  </div>
                  {grouped.length === 0 ? (
                    <div className="text-emerald-700">Sem irregularidades.</div>
                  ) : (
                    <div className="space-y-2.5">
                      {grouped.map((g) => (
                        <div key={g.key} className="break-inside-avoid rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <strong className="text-slate-900">{g.rule_code}</strong>
                              <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-bold text-slate-800">
                                {g.count} {g.count === 1 ? 'ocorrência' : 'ocorrências'}
                              </span>
                            </div>
                            <StatusBadge status={g.status_impact} />
                          </div>
                          {g.legal_basis && <div className="mb-1 text-[11px] text-slate-500">{g.legal_basis}</div>}
                          <p className="text-slate-800">{g.message}</p>
                          {g.suggestion && (
                            <div className="mt-2 rounded border border-brand-100 bg-white px-2.5 py-1.5 text-slate-700">
                              <strong className="text-brand-800">Sugestão para validação:</strong> {g.suggestion}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}
