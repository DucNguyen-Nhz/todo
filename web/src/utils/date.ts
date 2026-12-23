// Due-date, effort and recurrence parsing/formatting. Due dates are local calendar
// dates (YYYY-MM-DD) with no time component, so all maths is done on local Y/M/D.

export type Parsed<T> = { ok: true; value: T } | { ok: false; error: string }

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

const pad = (n: number) => String(n).padStart(2, '0')

export function toISODate(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export function todayISO(now: Date = new Date()): string {
  return toISODate(now)
}

/** Parses a strict YYYY-MM-DD into a local Date (midnight), or null if invalid. */
export function fromISODate(s: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s)
  if (!m) return null
  const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3])
  const date = new Date(y, mo - 1, d)
  if (date.getFullYear() !== y || date.getMonth() !== mo - 1 || date.getDate() !== d) return null
  return date
}

/** ISO date `n` days after `iso`. */
export function addDaysISO(iso: string, n: number): string {
  return toISODate(addDays(fromISODate(iso)!, n))
}

/** Whole days from `a` to `b` (both ISO dates). */
export function daysBetween(a: string, b: string): number {
  return Math.round((fromISODate(b)!.getTime() - fromISODate(a)!.getTime()) / 86_400_000)
}

/** Local midnight of an ISO date, as a UTC datetime for the API. */
export function localMidnight(iso: string): string {
  return fromISODate(iso)!.toISOString()
}

/** `11:20`, local time. */
export function formatTime(at: string): string {
  const d = new Date(at)
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function addDays(d: Date, n: number): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)
}

/**
 * Due input: `YYYY-MM-DD`, `today`, `tomorrow`, `+Nd`, `+Nw`; empty clears (value null).
 */
export function parseDue(input: string, now: Date = new Date()): Parsed<string | null> {
  const s = input.trim().toLowerCase()
  if (s === '') return { ok: true, value: null }
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  if (s === 'today') return { ok: true, value: toISODate(today) }
  if (s === 'tomorrow') return { ok: true, value: toISODate(addDays(today, 1)) }
  const rel = /^\+(\d+)([dw])$/.exec(s)
  if (rel) {
    const n = Number(rel[1]) * (rel[2] === 'w' ? 7 : 1)
    return { ok: true, value: toISODate(addDays(today, n)) }
  }
  if (fromISODate(s)) return { ok: true, value: s }
  return { ok: false, error: `invalid due "${input.trim()}" (use YYYY-MM-DD, today, tomorrow, +3d, +2w)` }
}

/** A due date is overdue when it is strictly before today. */
export function isOverdue(due: string | null | undefined, now: Date = new Date()): boolean {
  if (!due) return false
  return due < todayISO(now)
}

/** `12 Dec`; adds the year when the date is far (> ~6 months) from today. */
export function formatDue(due: string | null | undefined, now: Date = new Date()): string {
  if (!due) return '—'
  const d = fromISODate(due)
  if (!d) return due
  const base = `${d.getDate()} ${MONTHS[d.getMonth()]}`
  const diffDays = Math.abs(d.getTime() - new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()) / 86_400_000
  return diffDays > 183 ? `${base} ${d.getFullYear()}` : base
}

/** `Sun 13 Dec 2026` */
export function formatLongDate(now: Date = new Date()): string {
  return `${DAYS[now.getDay()]} ${now.getDate()} ${MONTHS[now.getMonth()]} ${now.getFullYear()}`
}

/** Effort input: `30m`, `1h`, `1h30m`, or bare minutes; empty clears (value null). */
export function parseEffort(input: string): Parsed<number | null> {
  const s = input.trim().toLowerCase().replace(/\s+/g, '')
  if (s === '') return { ok: true, value: null }
  if (/^\d+$/.test(s)) return { ok: true, value: Number(s) }
  const m = /^(?:(\d+)h)?(?:(\d+)m)?$/.exec(s)
  if (m && (m[1] !== undefined || m[2] !== undefined)) {
    return { ok: true, value: Number(m[1] ?? 0) * 60 + Number(m[2] ?? 0) }
  }
  return { ok: false, error: `invalid effort "${input.trim()}" (use 30m, 1h, 1h30m or minutes)` }
}

/** 90 → `1h30m`, 60 → `1h`, 30 → `30m`. */
export function formatEffort(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return ''
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (h === 0) return `${m}m`
  return m === 0 ? `${h}h` : `${h}h${m}m`
}

/** Recurrence input: `^\d+[dwmy]$` with N ≥ 1; empty clears (value null). */
export function parseRecurrence(input: string): Parsed<string | null> {
  const s = input.trim().toLowerCase()
  if (s === '') return { ok: true, value: null }
  if (s === 'does not repeat' || s === 'never') return { ok: true, value: null }
  const named = { daily: '1d', weekly: '1w', monthly: '1m', yearly: '1y' }[s]
  if (named) return { ok: true, value: named }
  const every = /^every (?:(\d+) )?(day|week|month|year)s?$/.exec(s)
  const m = every ? [s, every[1] ?? '1', every[2]![0]] : /^(\d+)([dwmy])$/.exec(s)
  if (m && Number(m[1]) > 0) return { ok: true, value: `${Number(m[1])}${m[2]}` }
  return { ok: false, error: `invalid recurrence "${input.trim()}" (use 1d, 2w, weekly, every 3 days)` }
}

const UNITS: Record<string, [string, string]> = { d: ['daily', 'days'], w: ['weekly', 'weeks'], m: ['monthly', 'months'], y: ['yearly', 'years'] }

/** `1w` → `weekly`, `3d` → `every 3 days`. */
export function formatRecurrence(r: string): string {
  const n = parseInt(r, 10)
  const unit = UNITS[r.slice(-1)]
  if (!unit || !n) return r
  return n === 1 ? unit[0] : `every ${n} ${unit[1]}`
}
