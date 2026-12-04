import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/api/client'

interface RulesetResponse {
  sources: Array<{ code: string; title: string; citation: string; published_at: string | null }>
  versions: Array<{ id: string; code: string; version: string; effective_from: string; approval_status: string; notes: string }>
  rules: Array<{
    id: string
    rule_code: string
    name: string
    legal_basis: string
    applicable_profiles: string[]
    approval_status: string
    severity: string
  }>
}

export function RulesPage() {
  const { data } = useQuery({
    queryKey: ['rulesets'],
    queryFn: () => apiFetch<RulesetResponse>('/rulesets'),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Administração de Regras Normativas</h1>
        <p className="text-sm text-slate-600">
          Catálogo versionado de fontes legais, vigências e regras determinísticas do motor.
        </p>
      </div>

      {data && (
        <>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">Fontes Normativas</h2>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {data.sources.map((s) => (
                <div key={s.code} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="font-bold text-slate-900">{s.title}</div>
                  <div className="mt-0.5 text-slate-600">{s.citation}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">Regras Ativas (Versão 2026.1)</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-3">Código</th>
                    <th className="py-2 pr-3">Regra</th>
                    <th className="py-2 pr-3">Fundamento Legal</th>
                    <th className="py-2 pr-3">Severidade</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.rules.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2.5 pr-3 font-bold text-slate-900">{r.rule_code}</td>
                      <td className="py-2.5 pr-3 text-slate-800">{r.name}</td>
                      <td className="py-2.5 pr-3 text-slate-600">{r.legal_basis}</td>
                      <td className="py-2.5 pr-3">{r.severity}</td>
                      <td className="py-2.5">
                        <span className="rounded bg-emerald-100 px-2 py-0.5 font-semibold text-emerald-800">
                          {r.approval_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
