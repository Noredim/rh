import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { BarChart3, Clock4, DollarSign } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

export function ExpansionAnalyticsPage() {
  const { activeTenant } = useAuth()

  // Indicative Payroll form
  const [refDate, setRefDate] = useState('2028-01-01')
  const [salary, setSalary] = useState('2000.00')
  const [ot50, setOt50] = useState(120)
  const [nightSec, setNightSec] = useState(3150)

  // Time Bank lookup
  const [selectedEmpId, setSelectedEmpId] = useState('')
  const [tbMinutes, setTbMinutes] = useState(60)

  const { data: report } = useQuery({
    queryKey: ['planned-vs-actual', activeTenant?.id],
    queryFn: () =>
      apiFetch<{
        planned_shifts_count: number
        actual_records_count: number
        actual_effective_hours: number
        actual_night_hours: number
        time_bank_net_minutes: number
        deviation_shifts: number
      }>('/reports/planned-vs-actual'),
    enabled: Boolean(activeTenant),
  })

  const { data: employees = [] } = useQuery({
    queryKey: ['employees', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; registration_number: string; full_name: string }>>('/employees'),
    enabled: Boolean(activeTenant),
  })

  const { data: timeBank, refetch: refetchBank } = useQuery({
    queryKey: ['time-bank', selectedEmpId],
    queryFn: () =>
      apiFetch<{
        balance_minutes: number
        balance_hours: number
        entries: Array<{ id: string; entry_date: string; entry_type: string; minutes: number }>
      }>(`/time-bank/${selectedEmpId}`),
    enabled: Boolean(selectedEmpId),
  })

  const addTimeBank = useMutation({
    mutationFn: (entry_type: 'CREDIT' | 'DEBIT') =>
      apiFetch('/time-bank', {
        method: 'POST',
        body: JSON.stringify({
          employee_id: selectedEmpId,
          entry_date: new Date().toISOString().slice(0, 10),
          entry_type,
          minutes: tbMinutes,
        }),
      }),
    onSuccess: () => void refetchBank(),
  })

  const payroll = useMutation({
    mutationFn: () =>
      apiFetch<{
        effective_divisor: number
        hourly_rate_brl: string
        overtime_50_brl: string
        night_equivalent_hours: string
        night_premium_brl: string
        total_gross_estimated_brl: string
        disclaimer: string
      }>('/payroll/estimate', {
        method: 'POST',
        body: JSON.stringify({
          reference_date: refDate,
          base_salary_brl: salary,
          overtime_50_minutes: ot50,
          night_physical_seconds: nightSec,
        }),
      }),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Análises, Banco de Horas e Folha Indicativa</h1>
        <p className="text-sm text-slate-600">
          Comparativo planejado × realizado, saldo de banco de horas e estimativa financeira em BRL.
        </p>
      </div>

      {/* Planned vs Actual */}
      {report && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900">Planejado × Realizado (RF024)</h2>
          </div>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Turnos Planejados</div>
              <div className="text-lg font-bold">{report.planned_shifts_count}</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Registros Realizados</div>
              <div className="text-lg font-bold">{report.actual_records_count}</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Horas Efetivas Apuradas</div>
              <div className="text-lg font-bold">{report.actual_effective_hours}h</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] text-slate-500">Saldo Banco de Horas</div>
              <div className="text-lg font-bold">{report.time_bank_net_minutes} min</div>
            </div>
          </div>
        </div>
      )}

      {/* Time Bank */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <Clock4 className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Banco de Horas por Funcionário (RN018)</h2>
        </div>

        <div className="mb-4 flex flex-wrap items-center gap-3 text-xs">
          <select
            value={selectedEmpId}
            onChange={(e) => setSelectedEmpId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2"
          >
            <option value="">Selecione um funcionário...</option>
            {employees.map((e) => (
              <option key={e.id} value={e.id}>
                {e.registration_number} — {e.full_name}
              </option>
            ))}
          </select>

          {selectedEmpId && (
            <>
              <input
                type="number"
                value={tbMinutes}
                onChange={(e) => setTbMinutes(Number(e.target.value))}
                className="w-24 rounded-lg border border-slate-300 px-2.5 py-2"
              />
              <button
                type="button"
                onClick={() => addTimeBank.mutate('CREDIT')}
                className="rounded-lg bg-emerald-600 px-3 py-2 font-semibold text-white"
              >
                + Crédito (min)
              </button>
              <button
                type="button"
                onClick={() => addTimeBank.mutate('DEBIT')}
                className="rounded-lg bg-amber-600 px-3 py-2 font-semibold text-white"
              >
                - Débito (min)
              </button>
            </>
          )}
        </div>

        {timeBank && (
          <div className="rounded-lg bg-slate-50 p-3 text-xs">
            <div className="font-bold text-slate-900">
              Saldo atual: {timeBank.balance_minutes} minutos ({timeBank.balance_hours}h)
            </div>
          </div>
        )}
      </div>

      {/* Indicative Payroll */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <DollarSign className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Folha Indicativa (BRL — Decimal)</h2>
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs md:grid-cols-5">
          <label>
            <span className="text-slate-600">Data de Referência</span>
            <input
              type="date"
              value={refDate}
              onChange={(e) => setRefDate(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label>
            <span className="text-slate-600">Salário Base (R$)</span>
            <input
              type="text"
              value={salary}
              onChange={(e) => setSalary(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label>
            <span className="text-slate-600">Extras 50% (min)</span>
            <input
              type="number"
              value={ot50}
              onChange={(e) => setOt50(Number(e.target.value))}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label>
            <span className="text-slate-600">Noturno Físico (seg)</span>
            <input
              type="number"
              value={nightSec}
              onChange={(e) => setNightSec(Number(e.target.value))}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => payroll.mutate()}
              className="w-full rounded-lg bg-brand-600 px-3 py-2 font-semibold text-white hover:bg-brand-700"
            >
              Calcular Folha
            </button>
          </div>
        </div>

        {payroll.data && (
          <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs space-y-1">
            <div>
              Divisor vigente: <strong>{payroll.data.effective_divisor}</strong> | Valor hora:{' '}
              <strong>R$ {payroll.data.hourly_rate_brl}</strong>
            </div>
            <div>
              Extras 50%: <strong>R$ {payroll.data.overtime_50_brl}</strong> | Adicional Noturno (
              {payroll.data.night_equivalent_hours}h eq.): <strong>R$ {payroll.data.night_premium_brl}</strong>
            </div>
            <div className="text-sm font-bold text-slate-900">
              Total Bruto Estimado: R$ {payroll.data.total_gross_estimated_brl}
            </div>
            <div className="text-[11px] text-slate-500">{payroll.data.disclaimer}</div>
          </div>
        )}
      </div>
    </div>
  )
}
