import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, Copy, Download, UserPlus } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

interface ModelItem {
  id: string
  name: string
  description: string
  regime: string
  legal_profile_code: string
  timezone: string
  status: string
  latest_version: {
    id: string
    version_number: number
    status: string
    cycle_type: string
    cycle_length_days: number
    anchor_date: string
  } | null
}

export function ModelsLibraryPage() {
  const { activeTenant } = useAuth()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const [tplName, setTplName] = useState('')
  const [tplCode, setTplCode] = useState('5X2_ADMIN')
  const [feedback, setFeedback] = useState<string | null>(null)

  // Apply-to-staff state (RF014)
  const [applyModel, setApplyModel] = useState<ModelItem | null>(null)
  const [planName, setPlanName] = useState('Escala Aplicada do Modelo')
  const [periodStart, setPeriodStart] = useState('2027-05-03')
  const [periodEnd, setPeriodEnd] = useState('2027-05-16')
  const [selectedEmps, setSelectedEmps] = useState<Record<string, { selected: boolean; offset: number }>>({})

  const { data: models = [], isLoading } = useQuery({
    queryKey: ['models', activeTenant?.id],
    queryFn: () => apiFetch<ModelItem[]>('/models'),
    enabled: Boolean(activeTenant),
  })

  const { data: employees = [] } = useQuery({
    queryKey: ['employees', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; registration_number: string; full_name: string }>>('/employees'),
    enabled: Boolean(activeTenant),
  })

  const copyMutation = useMutation({
    mutationFn: () =>
      apiFetch('/models/from-template', {
        method: 'POST',
        body: JSON.stringify({
          template_code: tplCode,
          name: tplName || `Cópia ${tplCode} ${new Date().toISOString().slice(11, 19)}`,
          anchor_date: '2027-01-04',
        }),
      }),
    onSuccess: () => {
      setTplName('')
      setFeedback('Template copiado para a biblioteca privada da empresa.')
      void qc.invalidateQueries({ queryKey: ['models'] })
    },
  })

  const homologateMutation = useMutation({
    mutationFn: ({ modelId, versionId }: { modelId: string; versionId: string }) =>
      apiFetch(`/models/${modelId}/versions/${versionId}/homologate`, { method: 'POST' }),
    onSuccess: () => {
      setFeedback('Versão homologada com sucesso.')
      void qc.invalidateQueries({ queryKey: ['models'] })
    },
    onError: (err: Error) => {
      setFeedback(`Bloqueio de homologação: ${err.message}`)
    },
  })

  const applyMutation = useMutation({
    mutationFn: () => {
      const allocations = Object.entries(selectedEmps)
        .filter(([, v]) => v.selected)
        .map(([employee_id, v]) => ({ employee_id, phase_offset_days: v.offset }))
      return apiFetch<{ plan_id: string; assignments_count: number; skipped_absence_days: number }>(
        '/plans/apply-model',
        {
          method: 'POST',
          body: JSON.stringify({
            model_id: applyModel?.id,
            plan_name: planName,
            period_start: periodStart,
            period_end: periodEnd,
            allocations,
          }),
        },
      )
    },
    onSuccess: (res) => {
      setApplyModel(null)
      setFeedback(
        `Modelo aplicado com sucesso (${res.assignments_count} alocações geradas, ${res.skipped_absence_days} dia(s) pulados por afastamento). Veja em Planejamento & Solver.`,
      )
      void qc.invalidateQueries({ queryKey: ['plans'] })
    },
    onError: (err: Error) => setFeedback(err.message),
  })

  const exportJson = async (modelId: string, name: string) => {
    const detail = await apiFetch<Record<string, unknown>>(`/models/${modelId}`)
    const blob = new Blob([JSON.stringify(detail, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${name.toLowerCase().replace(/\s+/g, '-')}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Biblioteca de Modelos Versionados</h1>
        <p className="text-sm text-slate-600">
          Modelos independentes de funcionários, com vínculo direto ao efetivo dentro da ferramenta.
        </p>
      </div>

      {feedback && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-800">
          <span>{feedback}</span>
          {feedback.includes('Planejamento') && (
            <button
              type="button"
              onClick={() => navigate('/planejamento')}
              className="rounded bg-brand-600 px-3 py-1 text-xs font-semibold text-white"
            >
              Abrir Matriz em Planejamento →
            </button>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Template Público</label>
          <select
            value={tplCode}
            onChange={(e) => setTplCode(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="5X2_ADMIN">5x2 Administrativo</option>
            <option value="12X36_DIURNO">12x36 Diurno</option>
            <option value="12X36_NOTURNO">12x36 Noturno</option>
            <option value="6X1_COMERCIO">6x1 Comércio</option>
          </select>
        </div>
        <div className="flex-1 min-w-[200px]">
          <label className="mb-1 block text-xs font-semibold text-slate-700">Nome do Novo Modelo Privado</label>
          <input
            type="text"
            value={tplName}
            onChange={(e) => setTplName(e.target.value)}
            placeholder="Ex.: Escala Operacional Unidade Matriz"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <button
          type="button"
          onClick={() => copyMutation.mutate()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
        >
          <Copy className="h-4 w-4" /> Copiar para Empresa
        </button>
      </div>

      {/* Apply Model to Staff Panel (RF014) */}
      {applyModel && (
        <div className="rounded-xl border-2 border-brand-600 bg-white p-5 shadow-md">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900">
              Aplicar Modelo &ldquo;{applyModel.name}&rdquo; ao Efetivo (RF014)
            </h2>
            <button
              type="button"
              onClick={() => setApplyModel(null)}
              className="text-xs font-medium text-slate-500 hover:text-slate-800"
            >
              Fechar
            </button>
          </div>

          <div className="mb-4 grid grid-cols-1 gap-3 text-xs md:grid-cols-3">
            <input
              value={planName}
              onChange={(e) => setPlanName(e.target.value)}
              placeholder="Nome da escala gerada"
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              type="date"
              value={periodStart}
              onChange={(e) => setPeriodStart(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              type="date"
              value={periodEnd}
              onChange={(e) => setPeriodEnd(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
          </div>

          <div className="mb-4 space-y-2 text-xs">
            <div className="font-semibold text-slate-700">Selecione os funcionários e a turma/defasagem inicial:</div>
            {employees.length === 0 ? (
              <div className="text-slate-500">Nenhum funcionário cadastrado. Cadastre em Cadastros & Efetivo.</div>
            ) : (
              employees.map((emp) => {
                const st = selectedEmps[emp.id] || { selected: false, offset: 0 }
                return (
                  <div key={emp.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 bg-slate-50 p-2">
                    <label className="flex items-center gap-2 font-medium">
                      <input
                        type="checkbox"
                        checked={st.selected}
                        onChange={(e) =>
                          setSelectedEmps((prev) => ({
                            ...prev,
                            [emp.id]: { ...st, selected: e.target.checked },
                          }))
                        }
                      />
                      <span>{emp.registration_number} — {emp.full_name}</span>
                    </label>
                    <label className="flex items-center gap-1.5 text-slate-600">
                      <span>Turma / Início no ciclo:</span>
                      <select
                        value={st.offset}
                        onChange={(e) =>
                          setSelectedEmps((prev) => ({
                            ...prev,
                            [emp.id]: { ...st, offset: Number(e.target.value) },
                          }))
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1"
                      >
                        <option value={0}>Dia 1 (Turma A)</option>
                        <option value={1}>Dia 2 (Turma B)</option>
                        <option value={2}>Dia 3 (Turma C)</option>
                        <option value={3}>Dia 4 (Turma D)</option>
                      </select>
                    </label>
                  </div>
                )
              })
            )}
          </div>

          <button
            type="button"
            onClick={() => applyMutation.mutate()}
            disabled={applyMutation.isPending}
            className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
          >
            {applyMutation.isPending ? 'Aplicando...' : 'Gerar Escala do Efetivo'}
          </button>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        {isLoading ? (
          <div className="p-6 text-sm text-slate-500">Carregando modelos...</div>
        ) : models.length === 0 ? (
          <div className="p-6 text-sm text-slate-500">Nenhum modelo cadastrado nesta empresa.</div>
        ) : (
          <div className="divide-y divide-slate-200">
            {models.map((m) => (
              <div key={m.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-900">{m.name}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                      {m.legal_profile_code}
                    </span>
                    {m.latest_version && (
                      <span
                        className={`rounded px-2 py-0.5 text-xs font-semibold ${
                          m.latest_version.status === 'homologated'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        v{m.latest_version.version_number} — {m.latest_version.status}
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">{m.description || 'Sem descrição'}</div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setApplyModel(m)
                      setPlanName(`Escala ${m.name}`)
                    }}
                    className="inline-flex items-center gap-1 rounded-md bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
                  >
                    <UserPlus className="h-3.5 w-3.5" /> Aplicar ao Efetivo
                  </button>
                  <button
                    type="button"
                    onClick={() => void exportJson(m.id, m.name)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" /> JSON
                  </button>
                  {m.latest_version && m.latest_version.status !== 'homologated' && (
                    <button
                      type="button"
                      onClick={() =>
                        homologateMutation.mutate({ modelId: m.id, versionId: m.latest_version!.id })
                      }
                      className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Homologar
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
