import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { authAPI } from '../services/api'
import { useAuth } from '../context/AuthContext'

function getErrorMessage(error, fallback) {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) return detail[0].msg
  return fallback
}

export default function AuthPage({ mode }) {
  const isSignup = mode === 'signup'
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    farm_name: '',
    password: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { refresh } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const destination = location.state?.from?.pathname || '/'
  const updateField = event => {
    setForm(current => ({ ...current, [event.target.name]: event.target.value }))
  }

  const submit = async event => {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (isSignup) {
        await authAPI.signup({
          full_name: form.full_name,
          email: form.email,
          phone: form.phone,
          farm_name: form.farm_name,
          password: form.password,
        })
      } else {
        await authAPI.signin({ email: form.email, password: form.password })
      }

      const user = await refresh()
      if (!user) {
        throw new Error('Your account was accepted, but the session could not be loaded. Please sign in again.')
      }
      navigate(destination, { replace: true })
    } catch (requestError) {
      setError(requestError.message && !requestError.response
        ? requestError.message
        : getErrorMessage(requestError, 'We could not complete that request. Please try again.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <aside className="auth-story">
        <Link className="auth-brand" to="/home" aria-label="GauRaksha home">
          Gau<span>Raksha</span>
        </Link>

        <div className="auth-story-content">
          <h1>Your farm records, in one private workspace.</h1>
          <p>
            Health, veterinary, milk, and finance records are scoped to the farm
            account you create.
          </p>
        </div>

        <p className="auth-privacy-note">
          <strong>Privacy boundary:</strong> other accounts are isolated in the
          app. Server and database administrators can still access stored records.
        </p>
      </aside>

      <section className="auth-form-side" aria-labelledby="auth-heading">
        <div className="auth-form-wrap">
          <h2 id="auth-heading">{isSignup ? 'Create your account' : 'Sign in to your farm'}</h2>
          <p className="auth-intro">
            {isSignup
              ? 'Your owner contact details stay private.'
              : 'Use the email address and password for your farm account.'}
          </p>

          <form className="auth-form" onSubmit={submit}>
            {isSignup && (
              <>
                <label className="auth-field">
                  Full name
                  <input
                    autoComplete="name"
                    name="full_name"
                    minLength={2}
                    maxLength={100}
                    value={form.full_name}
                    onChange={updateField}
                    placeholder="Your name"
                    required
                  />
                </label>
                <label className="auth-field">
                  Email address
                  <input
                    autoComplete="email"
                    name="email"
                    type="email"
                    maxLength={254}
                    value={form.email}
                    onChange={updateField}
                    placeholder="you@example.com"
                    required
                  />
                </label>
                <label className="auth-field">
                  Phone number
                  <input
                    autoComplete="tel"
                    name="phone"
                    type="tel"
                    minLength={5}
                    maxLength={40}
                    value={form.phone}
                    onChange={updateField}
                    placeholder="+91 00000 00000"
                    required
                  />
                </label>
                <label className="auth-field">
                  Farm name
                  <input
                    autoComplete="organization"
                    name="farm_name"
                    minLength={2}
                    maxLength={120}
                    value={form.farm_name}
                    onChange={updateField}
                    placeholder="Your farm"
                    required
                  />
                </label>
              </>
            )}

            {!isSignup && (
              <label className="auth-field">
                Email address
                <input
                  autoComplete="email"
                  name="email"
                  type="email"
                  maxLength={254}
                  value={form.email}
                  onChange={updateField}
                  placeholder="you@example.com"
                  required
                />
              </label>
            )}
            <label className="auth-field">
              Password
              <input
                autoComplete={isSignup ? 'new-password' : 'current-password'}
                name="password"
                type="password"
                minLength={isSignup ? 12 : 1}
                maxLength={128}
                value={form.password}
                onChange={updateField}
                placeholder={isSignup ? 'At least 12 characters' : 'Your password'}
                required
              />
            </label>

            {error && <p className="auth-error" role="alert">{error}</p>}

            <button
              className="auth-submit"
              type="submit"
              disabled={busy}
              onClick={() => {
                const requiredValues = isSignup
                  ? [form.full_name, form.email, form.phone, form.farm_name, form.password]
                  : [form.email, form.password]
                if (requiredValues.some(value => !value.trim())) setError('Complete each required field to continue.')
              }}
            >
              {busy
                ? (isSignup ? 'Creating account…' : 'Signing in…')
                : (isSignup ? 'Create private account' : 'Sign in')}
            </button>
          </form>

          <p className="auth-switch">
            {isSignup ? 'Already have an account?' : 'New to GauRaksha?'}{' '}
            <Link to={isSignup ? '/signin' : '/signup'} replace>
              {isSignup ? 'Sign in' : 'Create an account'}
            </Link>
          </p>
        </div>
      </section>
    </main>
  )
}
