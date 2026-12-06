import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { authAPI } from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    setStatus('loading')
    setError('')
    try {
      const response = await authAPI.me()
      setUser(response.data.user)
      setStatus('ready')
      return response.data.user
    } catch (requestError) {
      if (requestError.response?.status === 401) {
        setUser(null)
        setStatus('ready')
        return null
      }
      setError('GauRaksha could not reach the account service. Check your connection and try again.')
      setStatus('error')
      return null
    }
  }, [])

  useEffect(() => {
    refresh()
    const handleExpiredSession = () => {
      setUser(null)
      setStatus('ready')
      setError('')
    }
    window.addEventListener('gau:session-expired', handleExpiredSession)
    return () => window.removeEventListener('gau:session-expired', handleExpiredSession)
  }, [refresh])

  const signOut = useCallback(async () => {
    await authAPI.signout()
    setUser(null)
    setStatus('ready')
  }, [])

  const updateProfile = useCallback(async data => {
    const response = await authAPI.updateProfile(data)
    setUser(response.data.user)
    return response.data.user
  }, [])

  const value = useMemo(
    () => ({ user, status, error, refresh, signOut, updateProfile }),
    [user, status, error, refresh, signOut, updateProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider.')
  return context
}

export function RequireAuth() {
  const { user, status, error, refresh } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return <div className="auth-gate" role="status">Checking your farm account…</div>
  }
  if (status === 'error') {
    return (
      <div className="auth-gate" role="alert">
        <p>{error}</p>
        <button className="btn-primary" onClick={refresh}>Try again</button>
      </div>
    )
  }
  if (!user) {
    return <Navigate to="/signin" replace state={{ from: location }} />
  }
  return <Outlet />
}

export function RequireGuest() {
  const { user, status } = useAuth()
  const location = useLocation()
  if (status === 'loading') {
    return <div className="auth-gate" role="status">Checking your farm account…</div>
  }
  if (user) {
    const destination = location.state?.from?.pathname || '/'
    return <Navigate to={destination} replace />
  }
  return <Outlet />
}
