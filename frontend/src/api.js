// Cliente de la API: guarda el access token en memoria y el refresh token en localStorage,
// y renueva la sesión una vez si el access token venció.
const REFRESH_KEY = 'tt_refresh'
let accessToken = null
let refreshing = null
let sessionLostHandler = () => {}

export const setSessionLostHandler = (fn) => { sessionLostHandler = fn }

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

const LABELS = {
  email: 'El correo', password: 'La contraseña', full_name: 'El nombre', title: 'El título',
  description: 'La descripción', url: 'El enlace', message: 'El mensaje', note: 'La nota', comment: 'El comentario',
}

function describe422(item) {
  const field = LABELS[item.loc?.[item.loc.length - 1]] || 'Este campo'
  if (item.type === 'missing') return `${field} es obligatorio.`
  if (item.type === 'string_too_short') return `${field} es demasiado corto (mínimo ${item.ctx?.min_length} caracteres).`
  if (item.type === 'string_too_long') return `${field} es demasiado largo (máximo ${item.ctx?.max_length} caracteres).`
  if (item.loc?.includes('email')) return 'Escribe un correo válido.'
  if (item.type === 'value_error') return item.msg.replace(/^Value error, /, '')
  return `${field} no es válido.`
}

function messageOf(body, status) {
  if (body && typeof body.detail === 'string') return body.detail
  if (body && Array.isArray(body.detail)) return body.detail.map(describe422).join(' ')
  if (status === 0) return 'No hay conexión con el servidor.'
  return `Ocurrió un error inesperado (${status}).`
}

function store(tokens) {
  accessToken = tokens.access_token
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token)
}

function clearSession() {
  accessToken = null
  localStorage.removeItem(REFRESH_KEY)
}

async function refreshSession() {
  const token = localStorage.getItem(REFRESH_KEY)
  if (!token) return false
  if (!refreshing) {
    refreshing = fetch('/api/auth/refresh', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: token }),
    })
      .then(async (res) => {
        if (!res.ok) { clearSession(); sessionLostHandler(); return false }
        store(await res.json())
        return true
      })
      .catch(() => false)
      .finally(() => { refreshing = null })
  }
  return refreshing
}

export async function request(method, path, body, { auth = true } = {}) {
  const send = () => fetch('/api' + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(auth && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  let res
  try { res = await send() } catch { throw new ApiError(0, messageOf(null, 0)) }
  if (res.status === 401 && auth && localStorage.getItem(REFRESH_KEY) && (await refreshSession())) {
    try { res = await send() } catch { throw new ApiError(0, messageOf(null, 0)) }
  }
  if (res.status === 204) return null
  let data = null
  try { data = await res.json() } catch { /* sin cuerpo */ }
  if (!res.ok) throw new ApiError(res.status, messageOf(data, res.status))
  return data
}

export const api = {
  get: (path) => request('GET', path),
  post: (path, body = {}) => request('POST', path, body),
  patch: (path, body) => request('PATCH', path, body),
  del: (path) => request('DELETE', path),
}

export async function login(email, password, rememberMe) {
  store(await request('POST', '/auth/login', { email, password, remember_me: rememberMe }, { auth: false }))
}

export async function register(email, fullName, password) {
  await request('POST', '/auth/register', { email, full_name: fullName, password }, { auth: false })
  await login(email, password, false)
}

export async function restoreSession() {
  return (await refreshSession()) === true
}

export async function logout() {
  const token = localStorage.getItem(REFRESH_KEY)
  if (token) { try { await request('POST', '/auth/logout', { refresh_token: token }, { auth: false }) } catch { /* ya vencida */ } }
  clearSession()
}
