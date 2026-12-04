const TOKEN_KEY = 'wars_access_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`/api/v1${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    if (res.status === 401 && path !== '/auth/login') {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem('wars_auth_meta')
      window.dispatchEvent(new Event('wars:auth-expired'))
      throw new Error('Sua sessão expirou. Faça login novamente para continuar.')
    }
    let detail = `Erro ${res.status}`
    try {
      const errBody = await res.json()
      if (errBody?.detail) {
        detail = typeof errBody.detail === 'string' ? errBody.detail : JSON.stringify(errBody.detail)
      }
    } catch {
      // ignore parse error
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}
