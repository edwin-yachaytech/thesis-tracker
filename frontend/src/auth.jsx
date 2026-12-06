import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, login as apiLogin, logout as apiLogout, register as apiRegister, restoreSession, setSessionLostHandler } from './api'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  const [state, setState] = useState({ ready: false, me: null })

  const refreshMe = useCallback(async () => {
    try {
      setState({ ready: true, me: await api.get('/auth/me') })
    } catch {
      setState({ ready: true, me: null })
    }
  }, [])

  useEffect(() => {
    setSessionLostHandler(() => setState({ ready: true, me: null }))
    restoreSession().then((ok) => (ok ? refreshMe() : setState({ ready: true, me: null })))
  }, [refreshMe])

  const value = useMemo(() => ({
    ready: state.ready,
    me: state.me,
    user: state.me?.user ?? null,
    refreshMe,
    login: async (email, password, remember) => { await apiLogin(email, password, remember); await refreshMe() },
    register: async (email, name, password) => { await apiRegister(email, name, password); await refreshMe() },
    logout: async () => { await apiLogout(); setState({ ready: true, me: null }) },
  }), [state, refreshMe])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
