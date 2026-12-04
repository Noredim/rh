import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Calculator, Library, Scale, ShieldCheck } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

export function DashboardPage() {
  const { user, activeTenant } = useAuth()

  const { data: models = [] } = useQuery({
    queryKey: ['models', activeTenant?.id],
    queryFn: () => apiFetch<Array<{ id: string; name: string; regime: string; status: string }>>('/models'),
    enabled: Boolean(user && activeTenant),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          {activeTenant ? `Painel — ${activeTenant.trade_name}` : 'Dashboard Wars Lab'}
        </h1>
        <p className="text-sm text-slate-600">
          Gestão, simulação e auditoria determinística de jornadas de trabalho.
        </p>
      </div>

      {!activeTenant && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          Selecione uma empresa ativa no seletor superior para visualizar modelos e auditoria privados, ou utilize a Calculadora Avulsa.
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link
          to="/calculadora"
          className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-600"
        >
          <Calculator className="mt-0.5 h-6 w-6 text-brand-600" />
          <div>
            <div className="font-semibold text-slate-900">Calculadora de Escalas</div>
            <div className="mt-1 text-xs text-slate-500">Simular ciclos 5x2, 12x36 ou personalizados</div>
          </div>
        </Link>

        <Link
          to="/modelos"
          className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-600"
        >
          <Library className="mt-0.5 h-6 w-6 text-brand-600" />
          <div>
            <div className="font-semibold text-slate-900">Modelos Salvos ({models.length})</div>
            <div className="mt-1 text-xs text-slate-500">Biblioteca versionada e homologada da empresa</div>
          </div>
        </Link>

        <Link
          to="/regras"
          className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-600"
        >
          <Scale className="mt-0.5 h-6 w-6 text-brand-600" />
          <div>
            <div className="font-semibold text-slate-900">Catálogo Normativo</div>
            <div className="mt-1 text-xs text-slate-500">EC 141/2026, Decreto 13.173 e Portaria MTE 2.041</div>
          </div>
        </Link>
      </div>

      {activeTenant && models.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900">Modelos da Empresa Ativa</h2>
          </div>
          <div className="divide-y divide-slate-100">
            {models.map((m) => (
              <div key={m.id} className="flex items-center justify-between py-2.5 text-sm">
                <div>
                  <span className="font-medium text-slate-900">{m.name}</span>
                  <span className="ml-2 rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{m.regime}</span>
                </div>
                <span className="text-xs font-medium text-slate-500">{m.status}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
