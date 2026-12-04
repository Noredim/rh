import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from '@/features/auth/AuthContext'
import { AppShell } from '@/components/AppShell'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { CalculatorPage } from '@/pages/CalculatorPage'
import { ModelsLibraryPage } from '@/pages/ModelsLibraryPage'
import { RulesPage } from '@/pages/RulesPage'
import { TenantAdminPage } from '@/pages/TenantAdminPage'
import { AuditPage } from '@/pages/AuditPage'
import { PlatformAdminPage } from '@/pages/PlatformAdminPage'
import { OperationalCadastrosPage } from '@/pages/OperationalCadastrosPage'
import { CollectivePlanningPage } from '@/pages/CollectivePlanningPage'
import { ExpansionAnalyticsPage } from '@/pages/ExpansionAnalyticsPage'
import { ComparisonReportPage } from '@/pages/ComparisonReportPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

function AppRoutes() {
  const { user, isCalculatorOnly } = useAuth()

  if (isCalculatorOnly) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/calculadora"
          element={
            <AppShell>
              <CalculatorPage />
            </AppShell>
          }
        />
        <Route
          path="/comparativo"
          element={
            <AppShell>
              <ComparisonReportPage />
            </AppShell>
          }
        />
        <Route path="*" element={<Navigate to="/calculadora" replace />} />
      </Routes>
    )
  }

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/calculadora"
        element={
          <AppShell>
            <CalculatorPage />
          </AppShell>
        }
      />
      <Route
        path="/comparativo"
        element={
          <AppShell>
            <ComparisonReportPage />
          </AppShell>
        }
      />
      <Route
        path="/regras"
        element={
          <AppShell>
            <RulesPage />
          </AppShell>
        }
      />
      <Route
        path="/"
        element={
          user ? (
            <AppShell>
              <DashboardPage />
            </AppShell>
          ) : (
            <Navigate to="/calculadora" replace />
          )
        }
      />
      <Route
        path="/modelos"
        element={
          user ? (
            <AppShell>
              <ModelsLibraryPage />
            </AppShell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/operacao"
        element={
          user ? (
            <AppShell>
              <OperationalCadastrosPage />
            </AppShell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/planejamento"
        element={
          user ? (
            <AppShell>
              <CollectivePlanningPage />
            </AppShell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/analises"
        element={
          user ? (
            <AppShell>
              <ExpansionAnalyticsPage />
            </AppShell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/empresa"
        element={
          user ? (
            <AppShell>
              <TenantAdminPage />
            </AppShell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/auditoria"
        element={
          user ? (
            <AppShell>
              <AuditPage />
            </AppShell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/plataforma"
        element={
          user?.is_platform_admin ? (
            <AppShell>
              <PlatformAdminPage />
            </AppShell>
          ) : (
            <Navigate to="/" replace />
          )
        }
      />
    </Routes>
  )
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}

export default App
