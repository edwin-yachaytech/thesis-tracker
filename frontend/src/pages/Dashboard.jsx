import { Link } from 'react-router-dom'
import { api } from '../api'
import { Alert, Badge, Empty, ProgressBar, Spinner, useLoad } from '../ui'
import { dueLabel, fmtDateTime, fmtDay, STAGE_NAME } from '../util'

function Stat({ value, label, tone }) {
  return <div className={`stat${tone ? ` stat-${tone}` : ''}`}><strong>{value}</strong><span>{label}</span></div>
}

export default function Dashboard() {
  const { data, loading, error } = useLoad(() => api.get('/dashboard/supervisor'), [])
  if (loading) return <Spinner />
  if (error) return <Alert kind="error">{error.message}</Alert>
  const { projects, review_queue: queue } = data
  const overdue = projects.reduce((n, p) => n + p.progress.overdue, 0)

  return (
    <>
      <header className="page-head"><h1>Mis estudiantes</h1><p className="muted">Avance de cada trabajo de titulación que supervisas.</p></header>
      {projects.length === 0 ? (
        <Empty title="Aún no supervisas a nadie">
          Cuando un estudiante te invite por correo, abre el enlace del mensaje e inicia sesión con ese mismo correo para aceptar.
        </Empty>
      ) : (
        <>
          <div className="stats">
            <Stat value={projects.length} label={projects.length === 1 ? 'Estudiante' : 'Estudiantes'} />
            <Stat value={queue.length} label="Entregas por revisar" tone={queue.length ? 'blue' : ''} />
            <Stat value={overdue} label="Hitos atrasados" tone={overdue ? 'red' : ''} />
          </div>

          <section aria-labelledby="queue-title" className="card">
            <h2 id="queue-title">Por revisar</h2>
            {queue.length === 0 ? <p className="muted">No hay entregas esperando tu revisión.</p> : (
              <ul className="list">
                {queue.map((q) => (
                  <li key={q.milestone_id}>
                    <div>
                      <strong>{q.milestone_title}</strong> · {q.student_name}
                      <div className="muted small">{q.project_title} · versión {q.version} · enviada el {fmtDateTime(q.submitted_at)}</div>
                    </div>
                    <Link className="btn btn-primary btn-sm" to={`/proyectos/${q.project_id}?revisar=${q.milestone_id}`}>Revisar</Link>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="students-title">
            <h2 id="students-title" className="section-title">Avance por estudiante</h2>
            <div className="grid">
              {projects.map((p) => (
                <Link key={p.project_id} to={`/proyectos/${p.project_id}`} className="card card-link">
                  <div className="row-between">
                    <h3>{p.student.full_name}</h3>
                    <Badge group="project" value={p.status} />
                  </div>
                  <p className="muted">{p.title}</p>
                  <div className="row-between small"><span>{STAGE_NAME[p.current_stage]}</span><span>{p.progress.approved} de {p.progress.total} hitos · {p.progress.pct}%</span></div>
                  <ProgressBar pct={p.progress.pct} label={`Avance de ${p.student.full_name}`} />
                  <div className="chips">
                    {p.pending_reviews > 0 && <span className="badge badge-blue">{p.pending_reviews} por revisar</span>}
                    {p.progress.overdue > 0 && <span className="badge badge-red">{p.progress.overdue} atrasado{p.progress.overdue > 1 ? 's' : ''}</span>}
                    {p.next_due && <span className="muted small">Próxima fecha: {fmtDay(p.next_due)} · {dueLabel(p.next_due)}</span>}
                  </div>
                </Link>
              ))}
            </div>
          </section>
        </>
      )}
    </>
  )
}
