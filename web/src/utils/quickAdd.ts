// Reads fields off the end of quick-add text: "call dentist tomorrow, high priority".
// Only the end is read, so words inside a label ("write weekly report") stay put.
import type { TodoCreate } from '../api/types'
import { parseDue, parseEffort, parseRecurrence, toISODate } from './date'
import { URGENCY_LABELS } from './plan'

export type QuickAdd = Pick<TodoCreate, 'label' | 'due' | 'urgency' | 'effort' | 'recurrence'>

const DAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']

function nextWeekday(name: string, now: Date): string {
  const ahead = (DAYS.indexOf(name) - now.getDay() + 7) % 7 || 7
  return toISODate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + ahead))
}

const SEP = '(?:^|[\\s,]+)'
const at = (body: string) => new RegExp(`${SEP}${body}$`, 'i')

const RULES: { field: keyof QuickAdd; re: RegExp; read: (m: RegExpExecArray, now: Date) => string | number | null | undefined }[] = [
  {
    field: 'urgency',
    re: at('(low|medium|high|critical)\\s+(?:priority|urgency)'),
    read: (m) => URGENCY_LABELS.findIndex((l) => l.toLowerCase() === m[1]!.toLowerCase()),
  },
  {
    field: 'recurrence',
    re: at('(daily|weekly|monthly|yearly|every\\s+(?:\\d+\\s+)?(?:day|week|month|year)s?)'),
    read: (m) => value(parseRecurrence(m[1]!.replace(/\s+/g, ' '))),
  },
  { field: 'effort', re: at('~(\\d+h(?:\\d+m)?|\\d+m)'), read: (m) => value(parseEffort(m[1]!)) },
  {
    field: 'due',
    re: at(`(?:(?:on|by|due|next)\\s+)?(today|tomorrow|${DAYS.join('|')}|\\+\\d+[dw]|\\d{4}-\\d{2}-\\d{2})`),
    read: (m, now) => {
      const word = m[1]!.toLowerCase()
      return DAYS.includes(word) ? nextWeekday(word, now) : value(parseDue(word, now))
    },
  },
  { field: 'due', re: at('in\\s+(\\d+)\\s+(day|week)s?'), read: (m, now) => value(parseDue(`+${m[1]}${m[2]![0]!.toLowerCase()}`, now)) },
]

function value<T>(p: { ok: true; value: T } | { ok: false }): T | undefined {
  return p.ok ? p.value : undefined
}

export function parseQuickAdd(text: string, now: Date = new Date()): QuickAdd {
  let rest = text.trim()
  const out: QuickAdd = { label: rest }
  for (let found = true; found; ) {
    found = false
    for (const rule of RULES) {
      if (out[rule.field] !== undefined) continue
      const m = rule.re.exec(rest)
      if (!m) continue
      const v = rule.read(m, now)
      const left = rest.slice(0, m.index).replace(/[\s,]+$/, '')
      if (v === undefined || v === null || !left) continue // "tomorrow" alone is a label
      Object.assign(out, { [rule.field]: v })
      rest = left
      found = true
    }
  }
  out.label = rest
  return out
}
