import React from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  BarChart3,
  Building2,
  Calculator,
  CalendarRange,
  FileText,
  GitCompare,
  LayoutDashboard,
  Library,
  LogOut,
  Scale,
  Settings,
  Shield,
  Users,
} from 'lucide-react'
import { useAuth } from '@/features/auth/AuthContext'

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, activeTenant, availableTenants, isCalculatorOnly, switchTenant, logout } = useAuth()
  const location = useLocation()

  const navItems = [
    { to: '/calculadora', label: 'Calculadora de Escalas', icon: Calculator, public: true },
    { to: '/comparativo', label: 'Comparativo de Cálculos', icon: GitCompare, public: true },
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, public: false },
    { to: '/modelos', label: 'Biblioteca de Modelos', icon: Library, public: false },
    { to: '/operacao', label: 'Cadastros & Efetivo', icon: Users, public: false },
    { to: '/planejamento', label: 'Planejamento & Solver', icon: CalendarRange, public: false },
    { to: '/analises', label: 'Banco de Horas & Folha', icon: BarChart3, public: false },
    { to: '/regras', label: 'Regras Normativas', icon: Scale, public: true },
    { to: '/auditoria', label: 'Auditoria', icon: FileText, public: false },
    { to: '/empresa', label: 'Administração da Empresa', icon: Settings, public: false },
    ...(user?.is_platform_admin
      ? [{ to: '/plataforma', label: 'Painel SaaS', icon: Shield, public: false }]
      : []),
  ]

  const visibleItems = isCalculatorOnly
    ? navItems.filter((item) => item.to === '/calculadora' || item.to === '/comparativo')
    : navItems.filter((item) => item.public || Boolean(user))

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside className="hidden w-64 flex-col border-r border-slate-200 bg-white lg:flex print:hidden">
        <div className="flex h-16 items-center gap-2.5 border-b border-slate-200 px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white">
            WL
          </div>
          <div>
            <div className="text-sm font-bold text-slate-900">Wars Lab</div>
            <div className="text-[11px] text-slate-500">Motor de Jornadas e Escalas</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {visibleItems.map((item) => {
            const Icon = item.icon
            const active = location.pathname === item.to
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? 'bg-brand-50 text-brand-700'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            )
          })}
        </nav>

        <div className="border-t border-slate-200 p-4 text-xs text-slate-500">
          {user ? (
            <div className="space-y-2">
              <div className="font-medium text-slate-800">{user.full_name}</div>
              <div className="truncate">{user.email}</div>
              <button
                onClick={logout}
                className="flex w-full items-center justify-center gap-1.5 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sair
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="block w-full rounded-md bg-brand-600 px-3 py-2 text-center text-xs font-semibold text-white hover:bg-brand-700"
            >
              Entrar na Plataforma
            </Link>
          )}
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-8 print:hidden">
          <div className="flex items-center gap-3">
            <span className="text-sm font-semibold text-slate-700 lg:hidden">Wars Lab</span>
            {activeTenant && (
              <div className="flex items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs">
                <Building2 className="h-3.5 w-3.5 text-brand-600" />
                <span className="font-semibold text-slate-800">{activeTenant.trade_name}</span>
              </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            {availableTenants.length > 1 && (
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <span>Empresa ativa:</span>
                <select
                  aria-label="Selecionar empresa ativa"
                  value={activeTenant?.id || ''}
                  onChange={(e) => {
                    if (e.target.value) void switchTenant(e.target.value)
                  }}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800"
                >
                  <option value="" disabled>
                    Selecione...
                  </option>
                  {availableTenants.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.trade_name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {!user && (
              <Link
                to="/login"
                className="rounded-md bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
              >
                Login
              </Link>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 print:p-0">{children}</main>
      </div>
    </div>
  )
}
