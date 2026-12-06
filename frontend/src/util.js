export const STAGE_NAME = { T1: 'Titulación 1', T2: 'Titulación 2' }

// [texto, color] de cada estado
export const STATUS = {
  milestone: {
    pending: ['Pendiente', 'gray'], submitted: ['En revisión', 'blue'],
    changes_requested: ['Cambios solicitados', 'amber'], approved: ['Aprobado', 'green'],
  },
  project: {
    awaiting_supervisor: ['Esperando tutor', 'amber'], active: ['Activo', 'green'],
    completed: ['Completado', 'green'], archived: ['Archivado', 'gray'],
  },
  invitation: {
    pending: ['Pendiente', 'blue'], accepted: ['Aceptada', 'green'], declined: ['Rechazada', 'red'],
    cancelled: ['Cancelada', 'gray'], expired: ['Vencida', 'gray'],
  },
  decision: { comment: ['Comentó', 'gray'], approved: ['Aprobó', 'green'], changes_requested: ['Pidió cambios', 'amber'] },
}

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

// 'YYYY-MM-DD' como fecha local (evita el desfase por zona horaria)
export function parseDay(value) {
  const [y, m, d] = value.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function fmtDay(value) {
  if (!value) return ''
  const d = parseDay(value)
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`
}

// La API envía fechas y horas en UTC sin zona horaria
export function fmtDateTime(iso) {
  if (!iso) return ''
  const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z')
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}, ${hh}:${mm}`
}

export function daysUntil(value) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((parseDay(value) - today) / 86400000)
}

export function dueLabel(value) {
  if (!value) return null
  const n = daysUntil(value)
  if (n < 0) return `Venció hace ${-n} ${-n === 1 ? 'día' : 'días'}`
  if (n === 0) return 'Vence hoy'
  if (n === 1) return 'Vence mañana'
  return `Vence en ${n} días`
}

export const initials = (name) => name.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join('')
