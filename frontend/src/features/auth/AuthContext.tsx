import React, { createContext, useContext, useState, useCallback, useEffect } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { apiFetch, getStoredToken, setStoredToken } from '@/api/client'
import type { TenantSummary } from '@/types/api'

interface AuthState {
  token: string | null
  user: {
    user_id: string
    email: string
    full_name: string
    is_platform_admin: boolean
  } | null
  activeTenant: TenantSummary | null
  availableTenants: TenantSummary[]
  roles: string[]
  permissions: string[]
}

interface AuthContextValue extends AuthState {
  isCalculatorOnly: boolean
  login: (email: string, password: string) => Promise<{ isCalculatorOnly: boolean }>
  logout: () => void
  switchTenant: (tenantId: string) => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const AUTH_META_KEY = 'wars_auth_meta'

function loadMeta(): Omit<AuthState, 'token'> {
  try {
    const raw = localStorage.getItem(AUTH_META_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      return {
        user: parsed.user ?? null,
        activeTenant: parsed.activeTenant ?? null,
        availableTenants: parsed.availableTenants ?? [],
        roles: parsed.roles ?? [],
        permissions: parsed.permissions ?? [],
      }
    }
  } catch {
    // ignore
  }
  return { user: null, activeTenant: null, availableTenants: [], roles: [], permissions: [] }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient()
  const [state, setState] = useState<AuthState>(() => ({
    token: getStoredToken(),
    ...loadMeta(),
  }))

  const persist = (next: AuthState) => {
    setStoredToken(next.token)
    localStorage.setItem(
      AUTH_META_KEY,
      JSON.stringify({
        user: next.user,
        activeTenant: next.activeTenant,
        availableTenants: next.availableTenants,
        roles: next.roles,
        permissions: next.permissions,
      }),
    )
    setState(next)
  }

  const login = useCallback(async (email: string, password: string) => {
    const res = await apiFetch<{
      access_token: string
      user_id: string
      email: string
      full_name: string
      is_platform_admin: boolean
      active_tenant: TenantSummary | null
      available_tenants: TenantSummary[]
      roles?: string[]
      permissions?: string[]
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })

    const nextRoles = res.roles ?? []
    const calcOnly =
      !res.is_platform_admin &&
      nextRoles.length > 0 &&
      nextRoles.every((r) => r === 'APENAS_CALCULADORA')

    queryClient.clear()
    persist({
      token: res.access_token,
      user: {
        user_id: res.user_id,
        email: res.email,
        full_name: res.full_name,
        is_platform_admin: res.is_platform_admin,
      },
      activeTenant: res.active_tenant,
      availableTenants: res.available_tenants,
      roles: nextRoles,
      permissions: res.permissions ?? [],
    })
    return { isCalculatorOnly: calcOnly }
  }, [queryClient])

  const switchTenant = useCallback(async (tenantId: string) => {
    const res = await apiFetch<{
      access_token: string
      active_tenant: TenantSummary
      roles?: string[]
      permissions: string[]
    }>('/me/tenant-context', {
      method: 'POST',
      body: JSON.stringify({ tenant_id: tenantId }),
    })
    // MT010: Clear all cached queries on tenant switch so previous tenant data never leaks
    queryClient.clear()
    persist({
      ...state,
      token: res.access_token,
      activeTenant: res.active_tenant,
      roles: res.roles ?? [],
      permissions: res.permissions,
    })
  }, [queryClient, state])

  const logout = useCallback(() => {
    queryClient.clear()
    localStorage.removeItem(AUTH_META_KEY)
    setStoredToken(null)
    setState({ token: null, user: null, activeTenant: null, availableTenants: [], roles: [], permissions: [] })
  }, [queryClient])

  useEffect(() => {
    const onExpired = () => logout()
    window.addEventListener('wars:auth-expired', onExpired)
    return () => window.removeEventListener('wars:auth-expired', onExpired)
  }, [logout])

  const isCalculatorOnly =
    Boolean(state.user) &&
    !state.user?.is_platform_admin &&
    state.roles.length > 0 &&
    state.roles.every((r) => r === 'APENAS_CALCULADORA')

  return (
    <AuthContext.Provider value={{ ...state, isCalculatorOnly, login, logout, switchTenant }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
