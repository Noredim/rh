import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Cpu, CheckCircle2, Download, Eye, Upload } from 'lucide-react'
import { apiFetch, getStoredToken } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

interface PlanDetail {
  id: string
  name: string
  status: string
  period_start: string
  period_end: string
  validation_status: string
  employees: Array<{ id: string; registration_number: string; full_name: string }>
  shifts: Array<{ id: string; code: string; name: string; start_time: string; end_time: string; end_day_offset: number }>
  assignments: Array<{ id: string; employee_id: string; shift_template_id: string; work_date: string }>
}

export function CollectivePlanningPage() {
  const { activeTenant } = useAuth()
  const qc = useQueryClient()
  const [planName, setPlanName] = useState('Escala Operacional Mensal')
  const [start, setStart] = useState('2027-05-03')
  const [end, setEnd] = useState('2027-05-09')
  const [selectedPlanId, setSelectedPlanId] = useState<string | null>(null)
  const [cellOverrides, setCellOverrides] = useState<Record<string, 'T' | 'F' | 'FE' | 'FC'>>({})
  const [csvText, setCsvText] = useState('registration_number,work_date,shift_code\n1001,2027-05-03,M1')
  const [message, setMessage] = useState<string | null>(null)

  const { data: plans = [] } = useQuery({
    queryKey: ['plans', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; name: string; period_start: string; period_end: string; status: string }>>('/plans'),
    enabled: Boolean(activeTenant),
  })

  const { data: planDetail } = useQuery({
    queryKey: ['plan-detail', selectedPlanId],
    queryFn: () => apiFetch<PlanDetail>(`/plans/${selectedPlanId}`),
    enabled: Boolean(selectedPlanId),
  })

  const runSolver = useMutation({
    mutationFn: () =>
      apiFetch<{ status: string; plan_id: string | null; assignments_count: number; deficits: string[] }>(
        '/optimization-jobs',
        {
          method: 'POST',
          body: JSON.stringify({ plan_name: planName, period_start: start, period_end: end }),
        },
      ),
    onSuccess: (res) => {
      if (res.status === 'OPTIMAL' || res.status === 'FEASIBLE') {
        setMessage(`Solver ${res.status}: ${res.assignments_count} alocações geradas em rascunho.`)
        if (res.plan_id) setSelectedPlanId(res.plan_id)
      } else {
        setMessage(`Solver ${res.status}: ${res.deficits.join(' | ')}`)
      }
      void qc.invalidateQueries({ queryKey: ['plans'] })
    },
  })

  const publishPlan = useMutation({
    mutationFn: (id: string) => apiFetch(`/plans/${id}/publish`, { method: 'POST' }),
    onSuccess: () => {
      setMessage('Escala revalidada e publicada atomicamente.')
      void qc.invalidateQueries({ queryKey: ['plans'] })
      void qc.invalidateQueries({ queryKey: ['plan-detail', selectedPlanId] })
    },
    onError: (err: Error) => setMessage(`Bloqueio de publicação: ${err.message}`),
  })

  const previewImport = useMutation({
    mutationFn: () =>
      apiFetch<{ accepted_count: number; rejected_count: number }>('/imports', {
        method: 'POST',
        body: JSON.stringify({ csv_content: csvText }),
      }),
    onSuccess: (res) =>
      setMessage(`Prévia CSV: ${res.accepted_count} aceitas, ${res.rejected_count} rejeitadas.`),
  })

  const downloadCsv = async (planId: string) => {
    const token = getStoredToken()
    const res = await fetch(`/api/v1/exports/${planId}?fmt=csv`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    const text = await res.text()
    const blob = new Blob([text], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `escala-${planId.slice(0, 8)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const matrixDates = useMemo(() => {
    if (!planDetail) return []
    const dates: string[] = []
    const cur = new Date(planDetail.period_start + 'T00:00:00Z')
    const endDt = new Date(planDetail.period_end + 'T00:00:00Z')
    while (cur <= endDt && dates.length < 31) {
      dates.push(cur.toISOString().slice(0, 10))
      cur.setUTCDate(cur.getUTCDate() + 1)
    }
    return dates
  }, [planDetail])

  const matrixLookup = useMemo(() => {
    const map = new Map<string, string>()
    if (!planDetail) return map
    const shiftById = new Map(planDetail.shifts.map((s) => [s.id, s]))
    for (const a of planDetail.assignments) {
      const sh = shiftById.get(a.shift_template_id)
      map.set(`${a.employee_id}:${a.work_date}`, sh ? `${sh.start_time}–${sh.end_time}` : 'Turno')
    }
    return map
  }, [planDetail])

  const cycleCellTag = (key: string, current: 'T' | 'F' | 'FE' | 'FC') => {
    const order: Array<'T' | 'F' | 'FE' | 'FC'> = ['T', 'F', 'FE', 'FC']
    const next = order[(order.indexOf(current) + 1) % order.length]
    setCellOverrides((prev) => ({ ...prev, [key]: next }))
  }

  const WEEKDAY_SHORT = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Planejamento Coletivo e Geração Automática</h1>
        <p className="text-sm text-slate-600">
          Otimização com Google OR-Tools CP-SAT, matriz visual Funcionários × Datas e publicação atômica.
        </p>
      </div>

      {message && (
        <div className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-800">{message}</div>
      )}

      {/* CP-SAT Solver */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <Cpu className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Gerar Escala com Solver CP-SAT</h2>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <input
            value={planName}
            onChange={(e) => setPlanName(e.target.value)}
            placeholder="Nome da escala"
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="date"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <button
            type="button"
            onClick={() => runSolver.mutate()}
            disabled={runSolver.isPending}
            className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
          >
            {runSolver.isPending ? 'Otimizando...' : 'Gerar Escala'}
          </button>
        </div>
      </div>

      {/* Plans List */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">Planejamentos ({plans.length})</h2>
        <div className="divide-y divide-slate-100 text-xs">
          {plans.map((p) => (
            <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <div>
                <span className="font-semibold text-slate-900">{p.name}</span>{' '}
                <span className="text-slate-500">
                  ({p.period_start} a {p.period_end})
                </span>
                <span className="ml-2 rounded bg-slate-100 px-2 py-0.5 font-semibold">{p.status}</span>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedPlanId(p.id)}
                  className="inline-flex items-center gap-1 rounded border border-brand-300 bg-brand-50 px-2.5 py-1 font-semibold text-brand-700"
                >
                  <Eye className="h-3.5 w-3.5" /> Ver Matriz
                </button>
                <button
                  type="button"
                  onClick={() => void downloadCsv(p.id)}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 font-medium text-slate-700"
                >
                  <Download className="h-3.5 w-3.5" /> CSV
                </button>
                {p.status !== 'published' && (
                  <button
                    type="button"
                    onClick={() => publishPlan.mutate(p.id)}
                    className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Publicar
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Matrix Employees x Dates */}
      {planDetail && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900">
              Matriz Funcionários × Datas — {planDetail.name} ({planDetail.status})
            </h2>
            <span className="text-xs text-slate-500">{planDetail.assignments.length} alocações</span>
          </div>

          <div className="mb-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            Clique em qualquer célula para alternar o tipo do dia: <strong>T</strong> (Trabalho) → <strong>F</strong> (Folga) → <strong>FE</strong> (Feriado Trabalhado) → <strong>FC</strong> (Folga Compensatória).
          </div>

          <div className="mb-3 flex flex-wrap gap-3 text-[11px] font-medium text-slate-700">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded border border-emerald-300 bg-emerald-50" /> T — Trabalho
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded border border-slate-300 bg-slate-100" /> F — Folga
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded border border-amber-300 bg-amber-50" /> FE — Feriado Trabalhado
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded border border-sky-300 bg-sky-50" /> FC — Folga Compensatória
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded bg-rose-600" /> Domingo
            </span>
          </div>

          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr>
                  <th className="sticky left-0 z-10 bg-emerald-800 px-3 py-2 font-semibold text-white">Funcionário</th>
                  {matrixDates.map((d) => {
                    const dt = new Date(d + 'T00:00:00Z')
                    const wd = dt.getUTCDay()
                    const isSun = wd === 0
                    return (
                      <th
                        key={d}
                        className={`px-2 py-1.5 text-center font-semibold text-white ${
                          isSun ? 'bg-rose-600' : 'bg-emerald-700'
                        }`}
                      >
                        <div>{Number(d.slice(8, 10))}</div>
                        <div className="text-[10px] font-normal opacity-90">{WEEKDAY_SHORT[wd]}</div>
                      </th>
                    )
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {planDetail.employees.map((emp) => (
                  <tr key={emp.id}>
                    <td className="sticky left-0 z-10 bg-white px-3 py-2 font-semibold text-slate-900 whitespace-nowrap border-r border-slate-100">
                      {emp.full_name}
                      <div className="text-[10px] font-normal text-slate-500">Mat. {emp.registration_number}</div>
                    </td>
                    {matrixDates.map((d) => {
                      const key = `${emp.id}:${d}`
                      const shiftTime = matrixLookup.get(key)
                      const tag: 'T' | 'F' | 'FE' | 'FC' = cellOverrides[key] ?? (shiftTime ? 'T' : 'F')
                      const cellStyle =
                        tag === 'T'
                          ? 'bg-emerald-50/70 text-emerald-900'
                          : tag === 'FE'
                            ? 'bg-amber-50 text-amber-800'
                            : tag === 'FC'
                              ? 'bg-sky-50 text-sky-800'
                              : 'bg-white text-slate-500'
                      return (
                        <td
                          key={d}
                          onClick={() => cycleCellTag(key, tag)}
                          title="Clique para alternar T / F / FE / FC"
                          className={`cursor-pointer border-l border-slate-100 px-1.5 py-2 text-center select-none hover:opacity-80 ${cellStyle}`}
                        >
                          <div className="font-bold">{tag}</div>
                          {tag === 'T' && shiftTime && (
                            <div className="text-[9px] text-slate-600 whitespace-nowrap">{shiftTime}</div>
                          )}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CSV Import Preview */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-2 flex items-center gap-2">
          <Upload className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Prévia de Importação CSV (RF023)</h2>
        </div>
        <textarea
          rows={3}
          value={csvText}
          onChange={(e) => setCsvText(e.target.value)}
          className="mb-2 w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
        />
        <button
          type="button"
          onClick={() => previewImport.mutate()}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          Validar Prévia CSV
        </button>
      </div>
    </div>
  )
}
