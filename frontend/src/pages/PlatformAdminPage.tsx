import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/api/client'

interface TenantRow {
  id: string
  slug: string
  legal_name: string
  trade_name: string
  cnpj: string
  status: string
  responsible_email: string
}

export function PlatformAdminPage() {
  const qc = useQueryClient()
  const [slug, setSlug] = useState('')
  const [tradeName, setTradeName] = useState('')
  const [cnpj, setCnpj] = useState('')
  const [email, setEmail] = useState('')

  const { data: tenants = [] } = useQuery({
    queryKey: ['platform-tenants'],
    queryFn: () => apiFetch<TenantRow[]>('/platform/tenants'),
  })

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch('/platform/tenants', {
        method: 'POST',
        body: JSON.stringify({
          slug,
          legal_name: tradeName,
          trade_name: tradeName,
          cnpj,
          responsible_name: `Admin ${tradeName}`,
          responsible_email: email,
        }),
      }),
    onSuccess: () => {
      setSlug('')
      setTradeName('')
      setCnpj('')
      setEmail('')
      void qc.invalidateQueries({ queryKey: ['platform-tenants'] })
    },
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/platform/tenants/${id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['platform-tenants'] }),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Painel de Administração SaaS</h1>
        <p className="text-sm text-slate-600">Provisionamento, licenças e suspensão de empresas clientes.</p>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-5">
        <input
          placeholder="Slug (ex: empresa-delta)"
          value={slug}
          onChange={(e) => setSlug(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          placeholder="Nome Fantasia"
          value={tradeName}
          onChange={(e) => setTradeName(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          placeholder="CNPJ"
          value={cnpj}
          onChange={(e) => setCnpj(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          placeholder="E-mail Responsável"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <button
          type="button"
          onClick={() => createMutation.mutate()}
          className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
        >
          Provisionar Empresa
        </button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="py-2 pr-3">Empresa</th>
              <th className="py-2 pr-3">Slug</th>
              <th className="py-2 pr-3">CNPJ</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">Ações</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tenants.map((t) => (
              <tr key={t.id}>
                <td className="py-2.5 pr-3 font-semibold text-slate-900">{t.trade_name}</td>
                <td className="py-2.5 pr-3 text-slate-600">{t.slug}</td>
                <td className="py-2.5 pr-3 text-slate-600">{t.cnpj}</td>
                <td className="py-2.5 pr-3">
                  <span
                    className={`rounded px-2 py-0.5 font-semibold ${
                      t.status === 'active'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    {t.status}
                  </span>
                </td>
                <td className="py-2.5">
                  {t.status === 'active' ? (
                    <button
                      type="button"
                      onClick={() => statusMutation.mutate({ id: t.id, status: 'suspended' })}
                      className="rounded border border-rose-300 px-2.5 py-1 font-medium text-rose-700 hover:bg-rose-50"
                    >
                      Suspender
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => statusMutation.mutate({ id: t.id, status: 'active' })}
                      className="rounded border border-emerald-300 px-2.5 py-1 font-medium text-emerald-700 hover:bg-emerald-50"
                    >
                      Reativar
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
