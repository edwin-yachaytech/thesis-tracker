import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Badge, Spinner, useLoad, useToast } from '../ui'
import { fmtDay } from '../util'
import { AuthCard } from './Login'

function InvitationBody({ token }) {
  const { user, refreshMe, logout } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const { data, loading, error } = useLoad(() => api.get(`/invitations/${token}`), [token, user.id])
  const [busy, setBusy] = useState(false)
  const [answerError, setAnswerError] = useState('')

  if (loading) return <Spinner />
  if (error) return <section className="card"><h1>Invitación no disponible</h1><Alert kind="error">{error.message}</Alert></section>

  async function answer(kind) {
    setBusy(true)
    setAnswerError('')
    try {
      if (kind === 'accept') {
        const project = await api.post(`/invitations/${token}/accept`)
        await refreshMe()
        toast('Aceptaste la invitación. Ahora eres su tutor.')
        navigate(`/proyectos/${project.id}`, { replace: true })
      } else {
        await api.post(`/invitations/${token}/decline`)
        toast('Rechazaste la invitación.', 'info')
        navigate('/', { replace: true })
      }
    } catch (e) {
      setAnswerError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const answerable = data.status === 'pending' && data.email_matches && !data.is_own_project
  return (
    <section className="card invite-card" aria-labelledby="invite-title">
      <p className="eyebrow">Invitación de tutoría</p>
      <h1 id="invite-title">{data.student_name} te invita a ser su tutor</h1>
      <dl className="facts">
        <div><dt>Trabajo de titulación</dt><dd>{data.project_title}</dd></div>
        <div><dt>Invitación para</dt><dd>{data.invited_email}</dd></div>
        <div><dt>Estado</dt><dd><Badge group="invitation" value={data.status} /> {data.status === 'pending' && <span className="muted">vence el {fmtDay(data.expires_at.slice(0, 10))}</span>}</dd></div>
      </dl>
      {data.message && <blockquote className="quote">{data.message}</blockquote>}
      {data.is_own_project && <Alert kind="info">Esta es tu propia invitación. Solo la persona invitada puede responderla.</Alert>}
      {!data.is_own_project && !data.email_matches && (
        <Alert kind="warn">
          Iniciaste sesión como <strong>{user.email}</strong>, pero la invitación es para <strong>{data.invited_email}</strong>.{' '}
          <button type="button" className="link-btn" onClick={logout}>Salir y entrar con ese correo</button>
        </Alert>
      )}
      {data.status !== 'pending' && <Alert kind="info">Esta invitación ya no está disponible para responder.</Alert>}
      {answerable && (
        <>
          <p className="muted">Al aceptar serás su tutor en <strong>Titulación 1 y Titulación 2</strong>: revisarás sus entregas y aprobarás sus hitos.</p>
          {answerError && <Alert kind="error">{answerError}</Alert>}
          <div className="actions">
            <button type="button" className="btn btn-primary" disabled={busy} onClick={() => answer('accept')}>Aceptar ser su tutor</button>
            <button type="button" className="btn" disabled={busy} onClick={() => answer('decline')}>Rechazar</button>
          </div>
        </>
      )}
      <p className="muted small"><Link to="/">Ir al inicio</Link></p>
    </section>
  )
}

export default function InvitationPage() {
  const { token } = useParams()
  const { me } = useAuth()
  if (!me) {
    return (
      <div className="auth-layout single">
        <AuthCard
          defaultMode="register"
          intro="Te invitaron a ser tutor de un trabajo de titulación. Inicia sesión o crea una cuenta para responder."
          emailHint="Usa el mismo correo al que llegó la invitación."
        />
      </div>
    )
  }
  return <InvitationBody token={token} />
}
