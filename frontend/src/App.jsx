import { HashRouter, Link, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth'
import { Spinner, ToastProvider } from './ui'
import { initials } from './util'
import Dashboard from './pages/Dashboard'
import InvitationPage from './pages/InvitationPage'
import LoginPage from './pages/Login'
import ProjectPage from './pages/ProjectPage'

function NavBar() {
  const { me, logout } = useAuth()
  return (
    <header className="topbar">
      <div className="container topbar-inner">
        <Link to="/" className="brand">Seguimiento de titulación</Link>
        {me && (
          <nav aria-label="Principal">
            <NavLink to="/proyecto">Mi proyecto</NavLink>
            {me.supervised_count > 0 && <NavLink to="/estudiantes">Mis estudiantes</NavLink>}
          </nav>
        )}
        {me && (
          <div className="user-box">
            <span className="avatar" aria-hidden="true">{initials(me.user.full_name)}</span>
            <span className="user-name">{me.user.full_name}</span>
            <button type="button" className="btn btn-sm btn-ghost" onClick={logout}>Salir</button>
          </div>
        )}
      </div>
    </header>
  )
}

function RequireAuth({ children }) {
  const { me } = useAuth()
  return me ? children : <Navigate to="/ingresar" replace />
}

function Home() {
  const { me } = useAuth()
  if (!me.has_open_project && me.supervised_count > 0) return <Navigate to="/estudiantes" replace />
  return <Navigate to="/proyecto" replace />
}

function NotFound() {
  return <section className="card"><h1>Página no encontrada</h1><p><Link to="/">Volver al inicio</Link></p></section>
}

function Shell() {
  const { ready } = useAuth()
  if (!ready) return <div className="container"><Spinner /></div>
  return (
    <>
      <NavBar />
      <main className="container" id="contenido">
        <Routes>
          <Route path="/ingresar" element={<LoginPage />} />
          <Route path="/invitaciones/:token" element={<InvitationPage />} />
          <Route path="/" element={<RequireAuth><Home /></RequireAuth>} />
          <Route path="/proyecto" element={<RequireAuth><ProjectPage mine /></RequireAuth>} />
          <Route path="/estudiantes" element={<RequireAuth><Dashboard /></RequireAuth>} />
          <Route path="/proyectos/:id" element={<RequireAuth><ProjectPage /></RequireAuth>} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      <footer className="footer">
        <div className="container">Trabajo de titulación · <a href="/api/docs" target="_blank" rel="noopener noreferrer">Documentación de la API</a></div>
      </footer>
    </>
  )
}

export default function App() {
  return (
    <HashRouter>
      <AuthProvider>
        <ToastProvider>
          <Shell />
        </ToastProvider>
      </AuthProvider>
    </HashRouter>
  )
}
