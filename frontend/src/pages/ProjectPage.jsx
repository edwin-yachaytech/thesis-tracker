import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Badge, Empty, Field, Modal, ProgressBar, Spinner, useLoad, useToast } from '../ui'
import { dueLabel, fmtDateTime, fmtDay, STAGE_NAME } from '../util'

// ----------------------------------------------------------------------------- crear proyecto
function CreateProject({ onCreated }) {
  const { refreshMe } = useAuth()
  const [form, setForm] = useState({ title: '', description: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post('/projects', { title: form.title, description: form.description || null })
      await refreshMe()
      onCreated()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="two-col">
      <section className="card" aria-labelledby="create-title">
        <h1 id="create-title">Crea tu proyecto de titulación</h1>
        <p className="muted">Un solo proyecto cubre Titulación 1 y Titulación 2. Después podrás invitar a tu tutor.</p>
        <form onSubmit={submit} noValidate>
          <Field label="Título del trabajo">{(id) => <input id={id} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />}</Field>
          <Field label="Descripción" hint="Opcional. Una o dos frases sobre el problema que abordas.">
            {(id) => <textarea id={id} rows={4} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}
          </Field>
          {error && <Alert kind="error">{error}</Alert>}
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Creando…' : 'Crear proyecto'}</button>
        </form>
      </section>
      <aside className="card steps" aria-label="Cómo funciona">
        <h2>Cómo funciona</h2>
        <ol>
          <li><strong>Creas el proyecto</strong> con su título.</li>
          <li><strong>Invitas a tu tutor</strong> con su correo. Él decide si acepta.</li>
          <li><strong>Entregas el enlace</strong> de cada hito y él lo revisa.</li>
          <li><strong>Pasas a Titulación 2</strong> con el mismo tutor.</li>
        </ol>
      </aside>
    </div>
  )
}

// ----------------------------------------------------------------------------- invitación (estudiante)
function copyText(text) {
  if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text)
  const area = document.createElement('textarea')
  area.value = text
  document.body.appendChild(area)
  area.select()
  document.execCommand('copy')
  area.remove()
  return Promise.resolve()
}

function InvitePanel({ project, reload }) {
  const toast = useToast()
  const inv = project.invitation
  const [form, setForm] = useState({ email: '', message: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [mailWarning, setMailWarning] = useState('')
  const stored = inv ? sessionStorage.getItem(`tt_invite_${inv.id}`) : null

  async function send(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const out = await api.post(`/projects/${project.id}/invitations`, { email: form.email, message: form.message || null })
      sessionStorage.setItem(`tt_invite_${out.invitation.id}`, out.invite_url)
      setMailWarning(out.email_error || '')
      setForm({ email: '', message: '' })
      toast(out.email_sent ? 'Invitación enviada por correo.' : 'Invitación creada.', out.email_sent ? 'ok' : 'info')
      await reload()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function cancel() {
    try {
      await api.post(`/projects/${project.id}/invitations/${inv.id}/cancel`)
      toast('Invitación cancelada.', 'info')
      await reload()
    } catch (err) {
      setError(err.message)
    }
  }

  const pending = inv && inv.status === 'pending'
  return (
    <section className="card" aria-labelledby="invite-title">
      <h2 id="invite-title">Tu tutor</h2>
      {pending ? (
        <>
          <p>Invitaste a <strong>{inv.invited_email}</strong> <Badge group="invitation" value="pending" /></p>
          <p className="muted small">Vence el {fmtDay(inv.expires_at.slice(0, 10))}. El tutor debe abrir el enlace del correo e iniciar sesión con ese mismo correo.</p>
          {mailWarning && <Alert kind="warn">{mailWarning}</Alert>}
          {stored && (
            <div className="copy-row">
              <input readOnly value={stored} aria-label="Enlace de la invitación" onFocus={(e) => e.target.select()} />
              <button type="button" className="btn btn-sm" onClick={() => copyText(stored).then(() => toast('Enlace copiado.'))}>Copiar enlace</button>
            </div>
          )}
          {error && <Alert kind="error">{error}</Alert>}
          <button type="button" className="btn btn-sm" onClick={cancel}>Cancelar invitación</button>
        </>
      ) : (
        <>
          {inv && <Alert kind="info">La invitación a <strong>{inv.invited_email}</strong> fue <Badge group="invitation" value={inv.status} />. Puedes invitar a otro tutor.</Alert>}
          <p className="muted">Escribe el correo de tu tutor. Recibirá un enlace para aceptar o rechazar; si acepta, te acompañará en Titulación 1 y 2.</p>
          <form onSubmit={send} noValidate>
            <Field label="Correo del tutor">{(id) => <input id={id} type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />}</Field>
            <Field label="Mensaje" hint="Opcional. Preséntate y cuéntale de qué trata tu trabajo.">
              {(id) => <textarea id={id} rows={3} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />}
            </Field>
            {error && <Alert kind="error">{error}</Alert>}
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Enviando…' : 'Enviar invitación'}</button>
          </form>
        </>
      )}
    </section>
  )
}

// ----------------------------------------------------------------------------- modales
function SubmitModal({ milestone, onClose, onDone }) {
  const toast = useToast()
  const [form, setForm] = useState({ url: '', note: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const version = (milestone.latest_version || 0) + 1
  const last = milestone.submissions[milestone.submissions.length - 1]
  const lastReview = last?.reviews[last.reviews.length - 1]

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post(`/milestones/${milestone.id}/submissions`, { url: form.url, note: form.note || null })
      toast(`Entregaste la versión ${version}.`)
      onDone()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={`Entregar: ${milestone.title}`} onClose={onClose}>
      {milestone.status === 'changes_requested' && lastReview && (
        <Alert kind="warn"><strong>Cambios que pidió tu tutor:</strong> {lastReview.comment}</Alert>
      )}
      <form onSubmit={submit} noValidate>
        <Field label="Enlace a tu documento" hint="Drive, GitHub, Overleaf… Debe empezar con https://. Asegúrate de que tu tutor pueda abrirlo.">
          {(id) => <input id={id} type="url" placeholder="https://" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} required />}
        </Field>
        <Field label="Nota para tu tutor" hint="Opcional. Qué cambió o qué quieres que revise.">
          {(id) => <textarea id={id} rows={3} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />}
        </Field>
        {error && <Alert kind="error">{error}</Alert>}
        <div className="actions">
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Enviando…' : `Entregar versión ${version}`}</button>
          <button type="button" className="btn" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </Modal>
  )
}

function ReviewModal({ milestone, onClose, onDone }) {
  const toast = useToast()
  const latest = milestone.submissions[milestone.submissions.length - 1]
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function send(decision) {
    setBusy(true)
    setError('')
    try {
      await api.post(`/submissions/${latest.id}/reviews`, { decision, comment: comment || null })
      toast(decision === 'approved' ? 'Hito aprobado.' : decision === 'changes_requested' ? 'Pediste cambios al estudiante.' : 'Comentario enviado.')
      onDone()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={`Revisar: ${milestone.title}`} onClose={onClose} wide>
      <p>Versión {latest.version}, enviada el {fmtDateTime(latest.submitted_at)}.</p>
      <p><a href={latest.url} target="_blank" rel="noopener noreferrer" className="doc-link">Abrir el documento ↗</a></p>
      {latest.note && <blockquote className="quote">{latest.note}</blockquote>}
      <Field label="Comentario" hint="Obligatorio para pedir cambios o comentar. Es opcional al aprobar.">
        {(id) => <textarea id={id} rows={4} value={comment} onChange={(e) => setComment(e.target.value)} />}
      </Field>
      {error && <Alert kind="error">{error}</Alert>}
      <div className="actions">
        <button type="button" className="btn btn-success" disabled={busy} onClick={() => send('approved')}>Aprobar</button>
        <button type="button" className="btn btn-warn" disabled={busy} onClick={() => send('changes_requested')}>Pedir cambios</button>
        <button type="button" className="btn" disabled={busy} onClick={() => send('comment')}>Solo comentar</button>
      </div>
    </Modal>
  )
}

function MilestoneModal({ project, stage, milestone, onClose, onDone }) {
  const toast = useToast()
  const editing = Boolean(milestone)
  const [form, setForm] = useState({ title: milestone?.title || '', description: milestone?.description || '', due: milestone?.due_date || '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (editing) {
        await api.patch(`/milestones/${milestone.id}`, {
          title: form.title, description: form.description || '', due_date: form.due || null, clear_due_date: !form.due && Boolean(milestone.due_date),
        })
      } else {
        await api.post(`/projects/${project.id}/milestones`, { stage, title: form.title, description: form.description || null, due_date: form.due || null })
      }
      toast(editing ? 'Hito actualizado.' : 'Hito agregado.')
      onDone()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={editing ? 'Editar hito' : `Nuevo hito de ${STAGE_NAME[stage]}`} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <Field label="Título">{(id) => <input id={id} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />}</Field>
        <Field label="Descripción" hint="Opcional. Qué debe contener la entrega.">
          {(id) => <textarea id={id} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}
        </Field>
        <Field label="Fecha límite" hint="Opcional.">{(id) => <input id={id} type="date" value={form.due} onChange={(e) => setForm({ ...form, due: e.target.value })} />}</Field>
        {error && <Alert kind="error">{error}</Alert>}
        <div className="actions">
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Guardando…' : 'Guardar'}</button>
          <button type="button" className="btn" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </Modal>
  )
}

function ConfirmModal({ title, children, confirmLabel, danger, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function go() {
    setBusy(true)
    try { await onConfirm() } catch (e) { setError(e.message); setBusy(false) }
  }
  return (
    <Modal title={title} onClose={onClose}>
      {children}
      {error && <Alert kind="error">{error}</Alert>}
      <div className="actions">
        <button type="button" className={danger ? 'btn btn-danger' : 'btn btn-primary'} disabled={busy} onClick={go}>{confirmLabel}</button>
        <button type="button" className="btn" onClick={onClose}>Cancelar</button>
      </div>
    </Modal>
  )
}

// ----------------------------------------------------------------------------- hitos
function History({ milestone }) {
  if (milestone.submissions.length === 0) return <p className="muted small">Aún no hay entregas.</p>
  return (
    <ol className="history">
      {[...milestone.submissions].reverse().map((s) => (
        <li key={s.id}>
          <div className="row-between">
            <strong>Versión {s.version}</strong>
            <span className="muted small">{fmtDateTime(s.submitted_at)} · {s.submitted_by.full_name}</span>
          </div>
          <a href={s.url} target="_blank" rel="noopener noreferrer" className="doc-link">{s.url}</a>
          {s.note && <p className="small">{s.note}</p>}
          {s.reviews.map((r) => (
            <div key={r.id} className="review">
              <Badge group="decision" value={r.decision} /> <span className="muted small">{r.reviewer.full_name} · {fmtDateTime(r.created_at)}</span>
              {r.comment && <p className="small">{r.comment}</p>}
            </div>
          ))}
        </li>
      ))}
    </ol>
  )
}

function MilestoneCard({ m, project, locked, isStudent, isTutor, setModal }) {
  const [open, setOpen] = useState(false)
  const active = project.status === 'active'
  const canSubmit = isStudent && active && !locked && (m.status === 'pending' || m.status === 'changes_requested')
  const canReview = isTutor && active && m.status === 'submitted'
  const due = m.due_date ? dueLabel(m.due_date) : null
  return (
    <li className={`milestone${locked && isStudent ? ' locked' : ''}`}>
      <div className="milestone-main">
        <div className="row-between">
          <h4>{m.position}. {m.title}</h4>
          <Badge group="milestone" value={m.status} />
        </div>
        {m.description && <p className="muted small">{m.description}</p>}
        <div className="meta small">
          {m.due_date && <span className={m.is_overdue ? 'due overdue' : 'due'}>{fmtDay(m.due_date)} · {due}</span>}
          {m.latest_version && <span className="muted">Versión {m.latest_version}</span>}
        </div>
        <div className="actions tight">
          {canSubmit && <button type="button" className="btn btn-primary btn-sm" onClick={() => setModal({ type: 'submit', id: m.id })}>{m.status === 'changes_requested' ? 'Corregir y entregar' : 'Entregar'}</button>}
          {canReview && <button type="button" className="btn btn-primary btn-sm" onClick={() => setModal({ type: 'review', id: m.id })}>Revisar entrega</button>}
          {isTutor && active && <button type="button" className="btn btn-sm" onClick={() => setModal({ type: 'edit', id: m.id })}>Editar</button>}
          {isTutor && active && !m.latest_version && <button type="button" className="btn btn-sm" onClick={() => setModal({ type: 'delete', id: m.id })}>Eliminar</button>}
          {m.submissions.length > 0 && (
            <button type="button" className="link-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
              {open ? 'Ocultar historial' : `Historial (${m.submissions.length})`}
            </button>
          )}
        </div>
        {open && <History milestone={m} />}
      </div>
    </li>
  )
}

// ----------------------------------------------------------------------------- proyecto
function ProjectView({ project, reload, reviewParam, onParamUsed }) {
  const { refreshMe } = useAuth()
  const toast = useToast()
  const isStudent = project.my_role === 'student'
  const isTutor = project.my_role === 'supervisor'
  const [modal, setModal] = useState(null)
  const byId = (id) => project.milestones.find((m) => m.id === id)

  useEffect(() => {
    if (reviewParam) {
      const target = project.milestones.find((m) => String(m.id) === reviewParam && m.status === 'submitted')
      if (target && isTutor) setModal({ type: 'review', id: target.id })
      onParamUsed()  // quita ?revisar de la dirección para que recargar no reabra el modal
    }
    // solo al abrir la página desde la cola de revisiones
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const done = async () => { setModal(null); await reload(); await refreshMe() }
  const current = modal && modal.id ? byId(modal.id) : null
  const stages = ['T1', 'T2']

  return (
    <>
      <header className="project-head card">
        <div className="row-between wrap">
          <div>
            <p className="eyebrow">{isTutor ? `Estudiante: ${project.student.full_name}` : 'Mi proyecto de titulación'}</p>
            <h1>{project.title}</h1>
            {project.description && <p className="muted">{project.description}</p>}
          </div>
          <div className="chips">
            <span className="badge badge-navy">{STAGE_NAME[project.current_stage]}</span>
            <Badge group="project" value={project.status} />
          </div>
        </div>
        {project.progress.total > 0 && (
          <>
            <div className="row-between small progress-line">
              <span>{project.progress.approved} de {project.progress.total} hitos aprobados · {project.progress.pct}%</span>
              {project.progress.overdue > 0 && <span className="badge badge-red">{project.progress.overdue} atrasado{project.progress.overdue > 1 ? 's' : ''}</span>}
            </div>
            <ProgressBar pct={project.progress.pct} label="Avance del proyecto" />
          </>
        )}
        {isTutor && project.status === 'active' && project.current_stage === 'T1' && (
          <div className="advance">
            <button type="button" className="btn btn-primary" disabled={!project.can_advance_stage} onClick={() => setModal({ type: 'advance' })}>Pasar a Titulación 2</button>
            {!project.can_advance_stage && <span className="muted small">Se habilita cuando todos los hitos de Titulación 1 estén aprobados.</span>}
          </div>
        )}
        {project.status === 'completed' && <Alert kind="success">¡Proyecto completado! Todos los hitos de Titulación 2 fueron aprobados.</Alert>}
      </header>

      {isStudent && project.status === 'awaiting_supervisor' && <InvitePanel project={project} reload={reload} />}
      {project.supervisor && (
        <section className="card person" aria-label={isStudent ? 'Tu tutor' : 'Estudiante'}>
          <span className="avatar" aria-hidden="true">{(isStudent ? project.supervisor : project.student).full_name.split(' ').slice(0, 2).map((p) => p[0]).join('')}</span>
          <div>
            <div className="muted small">{isStudent ? 'Tu tutor en Titulación 1 y 2' : 'Estudiante'}</div>
            <strong>{(isStudent ? project.supervisor : project.student).full_name}</strong>
            <div className="muted small">{(isStudent ? project.supervisor : project.student).email}</div>
          </div>
        </section>
      )}

      {project.status === 'awaiting_supervisor' && !isStudent ? null : project.milestones.length === 0 ? (
        project.status === 'awaiting_supervisor' && <Empty title="Tus hitos aparecerán aquí">Cuando tu tutor acepte la invitación, se crearán los hitos de Titulación 1 y 2.</Empty>
      ) : (
        <div className="stages">
          {stages.map((stage) => {
            const list = project.milestones.filter((m) => m.stage === stage)
            const locked = stage !== project.current_stage && stage === 'T2' && project.status === 'active'
            return (
              <section key={stage} className="card" aria-labelledby={`stage-${stage}`}>
                <div className="row-between">
                  <h2 id={`stage-${stage}`}>{STAGE_NAME[stage]}</h2>
                  {locked && <span className="badge badge-gray">Bloqueada hasta terminar Titulación 1</span>}
                  {isTutor && project.status === 'active' && <button type="button" className="btn btn-sm" onClick={() => setModal({ type: 'create', stage })}>+ Hito</button>}
                </div>
                {list.length === 0 ? <p className="muted small">Sin hitos todavía.</p> : (
                  <ul className="milestones">
                    {list.map((m) => <MilestoneCard key={m.id} m={m} project={project} locked={locked} isStudent={isStudent} isTutor={isTutor} setModal={setModal} />)}
                  </ul>
                )}
              </section>
            )
          })}
        </div>
      )}

      {isStudent && project.status !== 'archived' && project.status !== 'completed' && (
        <p className="small muted foot-action">
          ¿Quieres empezar de nuevo con otro tema o con otro tutor?{' '}
          <button type="button" className="link-btn" onClick={() => setModal({ type: 'archive' })}>Archivar este proyecto</button>
        </p>
      )}

      {modal?.type === 'submit' && current && <SubmitModal milestone={current} onClose={() => setModal(null)} onDone={done} />}
      {modal?.type === 'review' && current && <ReviewModal milestone={current} onClose={() => setModal(null)} onDone={done} />}
      {modal?.type === 'edit' && current && <MilestoneModal project={project} stage={current.stage} milestone={current} onClose={() => setModal(null)} onDone={done} />}
      {modal?.type === 'create' && <MilestoneModal project={project} stage={modal.stage} onClose={() => setModal(null)} onDone={done} />}
      {modal?.type === 'delete' && current && (
        <ConfirmModal title="Eliminar hito" confirmLabel="Eliminar" danger onClose={() => setModal(null)}
          onConfirm={async () => { await api.del(`/milestones/${current.id}`); toast('Hito eliminado.', 'info'); await done() }}>
          <p>Vas a eliminar <strong>{current.title}</strong>. Solo se pueden eliminar hitos sin entregas.</p>
        </ConfirmModal>
      )}
      {modal?.type === 'advance' && (
        <ConfirmModal title="Pasar a Titulación 2" confirmLabel="Pasar a Titulación 2" onClose={() => setModal(null)}
          onConfirm={async () => { await api.post(`/projects/${project.id}/advance-stage`); toast('El proyecto pasó a Titulación 2.'); await done() }}>
          <p>Los hitos de Titulación 1 están aprobados. Al pasar de etapa, el estudiante podrá entregar los hitos de Titulación 2.</p>
        </ConfirmModal>
      )}
      {modal?.type === 'archive' && (
        <ConfirmModal title="Archivar el proyecto" confirmLabel="Archivar" danger onClose={() => setModal(null)}
          onConfirm={async () => { await api.post(`/projects/${project.id}/archive`); toast('Proyecto archivado.', 'info'); await done() }}>
          <p>El proyecto dejará de estar activo y quedará guardado, con todo su historial. Podrás crear otro proyecto e invitar a un tutor distinto.</p>
        </ConfirmModal>
      )}
    </>
  )
}

export default function ProjectPage({ mine }) {
  const { id } = useParams()
  const [search, setSearch] = useSearchParams()
  const { data: project, loading, error, reload } = useLoad(
    () => (mine ? api.get('/projects/mine') : api.get(`/projects/${id}`)), [mine, id])
  if (loading) return <Spinner />
  if (error) return <section className="card"><Alert kind="error">{error.message}</Alert><p><Link to="/">Volver al inicio</Link></p></section>
  if (!project) return <CreateProject onCreated={reload} />
  return <ProjectView key={project.id} project={project} reload={reload} reviewParam={search.get('revisar')}
    onParamUsed={() => setSearch({}, { replace: true })} />
}
