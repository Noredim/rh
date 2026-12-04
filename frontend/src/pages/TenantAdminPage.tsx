import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { ShieldCheck, UserPlus } from 'lucide-react'
import { apiFetch } from '@/api/client'
import { useAuth } from '@/features/auth/AuthContext'

interface RoleItem {
  id: string
  code: string
  name: string
  description: string
}

interface TenantUserItem {
  membership_id: string
  user_id: string
  email: string
  full_name: string
  status: string
  roles: string[]
}

export function TenantAdminPage() {
  const { activeTenant } = useAuth()
  const qc = useQueryClient()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [roleCode, setRoleCode] = useState('APENAS_CALCULADORA')
  const [userFeedback, setUserFeedback] = useState<string | null>(null)

  const { data: roles = [] } = useQuery({
    queryKey: ['tenant-roles', activeTenant?.id],
    queryFn: () => apiFetch<RoleItem[]>('/tenant/roles'),
    enabled: Boolean(activeTenant),
  })

  const { data: users = [] } = useQuery({
    queryKey: ['tenant-users', activeTenant?.id],
    queryFn: () => apiFetch<TenantUserItem[]>('/tenant/users'),
    enabled: Boolean(activeTenant),
  })

  const createUserMutation = useMutation({
    mutationFn: () => {
      if (!fullName.trim() || !email.trim() || !password.trim()) {
        throw new Error('Preencha nome completo, e-mail e senha.')
      }
      return apiFetch('/tenant/users', {
        method: 'POST',
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          role_code: roleCode,
        }),
      })
    },
    onSuccess: () => {
      setUserFeedback(`Usuário "${email.trim()}" criado com perfil ${roleCode}!`)
      setFullName('')
      setEmail('')
      setPassword('')
      void qc.invalidateQueries({ queryKey: ['tenant-users', activeTenant?.id] })
    },
  })

  const updateRoleMutation = useMutation({
    mutationFn: ({ membershipId, nextRole }: { membershipId: string; nextRole: string }) =>
      apiFetch(`/tenant/users/${membershipId}/role`, {
        method: 'PATCH',
        body: JSON.stringify({ role_code: nextRole }),
      }),
    onSuccess: () => {
      setUserFeedback('Perfil do usuário atualizado.')
      void qc.invalidateQueries({ queryKey: ['tenant-users', activeTenant?.id] })
    },
  })

  const updateStatusMutation = useMutation({
    mutationFn: ({ membershipId, status }: { membershipId: string; status: string }) =>
      apiFetch(`/tenant/users/${membershipId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['tenant-users', activeTenant?.id] })
    },
  })

  const { data: settings } = useQuery({
    queryKey: ['tenant-settings', activeTenant?.id],
    queryFn: () =>
      apiFetch<{
        default_timezone: string
        default_legal_profile_code: string
        allow_overtime_default: boolean
        onboarding_completed: boolean
      }>('/tenant/settings'),
    enabled: Boolean(activeTenant),
  })

  const { data: companies = [] } = useQuery({
    queryKey: ['tenant-companies', activeTenant?.id],
    queryFn: () =>
      apiFetch<Array<{ id: string; legal_name: string; cnpj: string; units: Array<{ id: string; code: string; name: string }> }>>('/tenant/companies'),
    enabled: Boolean(activeTenant),
  })

  const completeOnboarding = useMutation({
    mutationFn: () =>
      apiFetch('/tenant/settings', {
        method: 'PUT',
        body: JSON.stringify({ onboarding_completed: true }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['tenant-settings'] }),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Administração da Empresa</h1>
        <p className="text-sm text-slate-600">
          Crie usuários, selecione perfis de acesso e gerencie configurações da empresa ativa.
        </p>
      </div>

      {/* User & Role Management */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2">
          <UserPlus className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-900">Criar Usuário e Selecionar Perfil</h2>
        </div>

        {userFeedback && (
          <div className="mb-3 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
            {userFeedback}
          </div>
        )}
        {(createUserMutation.error || updateRoleMutation.error) && (
          <div className="mb-3 rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800">
            {((createUserMutation.error || updateRoleMutation.error) as Error).message}
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Nome Completo</label>
            <input
              type="text"
              placeholder="Ex.: João Silva"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">E-mail</label>
            <input
              type="email"
              placeholder="usuario@empresa.com.br"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Senha</label>
            <input
              type="password"
              placeholder="Senha inicial"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Perfil (Role)</label>
            <select
              value={roleCode}
              onChange={(e) => setRoleCode(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
            >
              {roles.map((r) => (
                <option key={r.code} value={r.code}>
                  {r.name} ({r.code})
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => {
                setUserFeedback(null)
                createUserMutation.mutate()
              }}
              disabled={createUserMutation.isPending}
              className="w-full rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {createUserMutation.isPending ? 'Criando...' : '+ Criar Usuário'}
            </button>
          </div>
        </div>

        {roles.find((r) => r.code === roleCode)?.description && (
          <p className="mt-2 text-[11px] text-slate-500">
            <ShieldCheck className="mr-1 inline h-3.5 w-3.5 text-brand-600" />
            <strong>{roles.find((r) => r.code === roleCode)?.name}:</strong>{' '}
            {roles.find((r) => r.code === roleCode)?.description}
          </p>
        )}

        <div className="mt-5 overflow-x-auto rounded-lg border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-600">
              <tr>
                <th className="px-3 py-2">Nome</th>
                <th className="px-3 py-2">E-mail</th>
                <th className="px-3 py-2">Perfil de Acesso</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {users.map((u) => {
                const currentRole = u.roles[0] || ''
                return (
                  <tr key={u.membership_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-semibold text-slate-900">{u.full_name}</td>
                    <td className="px-3 py-2 text-slate-600">{u.email}</td>
                    <td className="px-3 py-2">
                      <select
                        value={currentRole}
                        onChange={(e) =>
                          updateRoleMutation.mutate({ membershipId: u.membership_id, nextRole: e.target.value })
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs font-medium"
                      >
                        {roles.map((r) => (
                          <option key={r.code} value={r.code}>
                            {r.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          u.status === 'active'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-slate-200 text-slate-700'
                        }`}
                      >
                        {u.status === 'active' ? 'Ativo' : 'Inativo'}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right">
                      <button
                        type="button"
                        onClick={() =>
                          updateStatusMutation.mutate({
                            membershipId: u.membership_id,
                            status: u.status === 'active' ? 'inactive' : 'active',
                          })
                        }
                        className="rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        {u.status === 'active' ? 'Desativar' : 'Ativar'}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {settings && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">Configurações da Empresa</h2>
          <div className="grid grid-cols-1 gap-3 text-sm md:grid-cols-3">
            <div>
              <span className="text-xs text-slate-500">Timezone Padrão:</span>
              <div className="font-medium">{settings.default_timezone}</div>
            </div>
            <div>
              <span className="text-xs text-slate-500">Perfil Legal Padrão:</span>
              <div className="font-medium">{settings.default_legal_profile_code}</div>
            </div>
            <div>
              <span className="text-xs text-slate-500">Onboarding:</span>
              <div className="flex items-center gap-2">
                <span className="font-medium">{settings.onboarding_completed ? 'Concluído' : 'Pendente'}</span>
                {!settings.onboarding_completed && (
                  <button
                    type="button"
                    onClick={() => completeOnboarding.mutate()}
                    className="rounded bg-brand-600 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    Concluir
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">Empresas e Unidades Vinculadas</h2>
        {companies.map((c) => (
          <div key={c.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <div className="font-bold text-slate-900">{c.legal_name} — CNPJ: {c.cnpj}</div>
            <div className="mt-1 text-slate-600">
              Unidades: {c.units.map((u) => `${u.code} (${u.name})`).join(', ')}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
