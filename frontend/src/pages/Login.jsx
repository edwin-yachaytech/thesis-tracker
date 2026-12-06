import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { Alert, Field } from '../ui'

export function AuthCard({ intro, defaultMode = 'login', emailHint }) {
  const { login, register } = useAuth()
  const [mode, setMode] = useState(defaultMode)
  const [form, setForm] = useState({ email: '', name: '', password: '', remember: false })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'login') await login(form.email, form.password, form.remember)
      else await register(form.email, form.name, form.password)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card auth-card" aria-labelledby="auth-title">
      <h1 id="auth-title">{mode === 'login' ? 'Ingresar' : 'Crear cuenta'}</h1>
      {intro && <p className="muted">{intro}</p>}
      <div className="tabs" role="tablist">
        <button type="button" role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'tab active' : 'tab'} onClick={() => setMode('login')}>Ya tengo cuenta</button>
        <button type="button" role="tab" aria-selected={mode === 'register'} className={mode === 'register' ? 'tab active' : 'tab'} onClick={() => setMode('register')}>Soy nuevo</button>
      </div>
      <form onSubmit={submit} noValidate>
        {mode === 'register' && (
          <Field label="Nombre y apellido">{(id) => <input id={id} autoComplete="name" value={form.name} onChange={set('name')} required />}</Field>
        )}
        <Field label="Correo" hint={emailHint}>
          {(id) => <input id={id} type="email" autoComplete="email" value={form.email} onChange={set('email')} required />}
        </Field>
        <Field label="Contraseña" hint={mode === 'register' ? 'Mínimo 8 caracteres.' : undefined}>
          {(id) => <input id={id} type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={form.password} onChange={set('password')} required />}
        </Field>
        {mode === 'login' && (
          <label className="check"><input type="checkbox" checked={form.remember} onChange={set('remember')} /> Mantener la sesión 30 días</label>
        )}
        {error && <Alert kind="error">{error}</Alert>}
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? 'Un momento…' : mode === 'login' ? 'Ingresar' : 'Crear cuenta'}
        </button>
      </form>
    </section>
  )
}

export default function LoginPage() {
  const { me } = useAuth()
  if (me) return <Navigate to="/" replace />
  return (
    <div className="auth-layout">
      <div className="auth-side">
        <h2>Tu titulación, paso a paso</h2>
        <ul>
          <li><strong>Invita a tu tutor</strong> por correo; él decide si acepta.</li>
          <li><strong>Un solo tutor</strong> para Titulación 1 y Titulación 2.</li>
          <li><strong>Hitos y entregas</strong> con historial de comentarios.</li>
        </ul>
      </div>
      <AuthCard />
    </div>
  )
}
