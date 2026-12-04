import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

interface AuditItem {
  id: string
  action: string
  resource_type: string
  resource_id: string | null
  decision: string
  created_at: string
}

export function AuditPage() {
  const { activeTenant } = useAuth()
  const { data: events = [] } = useQuery({
    queryKey: ['tenant-audit', activeTenant?.id],
    queryFn: () => apiFetch<AuditItem[]>('/tenant/audit'),
    enabled: Boolean(activeTenant),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Trilha de Auditoria</h1>
        <p className="text-sm text-slate-600">Eventos segregados exclusivamente para a empresa ativa.</p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="py-2 pr-3">Data/Hora</th>
              <th className="py-2 pr-3">Ação</th>
              <th className="py-2 pr-3">Recurso</th>
              <th className="py-2">Decisão</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {events.map((e) => (
              <tr key={e.id}>
                <td className="py-2 pr-3 text-slate-600">{new Date(e.created_at).toLocaleString('pt-BR')}</td>
                <td className="py-2 pr-3 font-semibold text-slate-900">{e.action}</td>
                <td className="py-2 pr-3 text-slate-700">{e.resource_type}</td>
                <td className="py-2">{e.decision}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
