import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'

export default function AccountPage() {
  const { user, updateProfile } = useAuth()
  const [form, setForm] = useState({
    full_name: user.full_name,
    phone: user.phone,
    farm_name: user.farm_name,
  })
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setForm({
      full_name: user.full_name,
      phone: user.phone,
      farm_name: user.farm_name,
    })
  }, [user])

  const updateField = event => {
    setForm(current => ({ ...current, [event.target.name]: event.target.value }))
    setMessage('')
    setError('')
  }

  const submit = async event => {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    setError('')
    try {
      await updateProfile(form)
      setMessage('Your contact details have been updated.')
    } catch (requestError) {
      const detail = requestError.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'We could not update your details. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="account-page">
      <header className="page-header">
        <h1>Farm account</h1>
        <p>Manage the owner contact details connected to this private workspace.</p>
      </header>

      <form className="account-panel" onSubmit={submit}>
        <div className="account-panel-heading">
          <h2>Owner and farm details</h2>
          <p>
            Your contact details are private from other farm accounts. Server
            and database administrators can still access stored records.
          </p>
        </div>

        <label className="auth-field">
          Full name
          <input
            autoComplete="name"
            name="full_name"
            minLength={2}
            maxLength={100}
            value={form.full_name}
            onChange={updateField}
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
            required
          />
        </label>
        <label className="auth-field">
          Email address
          <input value={user.email} type="email" readOnly aria-describedby="account-email-note" />
          <span className="account-field-note" id="account-email-note">
            Email changes are not available here.
          </span>
        </label>

        {message && <p className="account-message" role="status">{message}</p>}
        {error && <p className="auth-error account-message" role="alert">{error}</p>}

        <div className="account-actions">
          <button className="auth-submit" type="submit" disabled={busy}>
            {busy ? 'Saving details…' : 'Save changes'}
          </button>
        </div>
      </form>
    </section>
  )
}
