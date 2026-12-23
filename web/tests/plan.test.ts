import { describe, expect, it } from 'vitest'
import { addDaysISO, daysBetween, formatRecurrence, parseRecurrence } from '../src/utils/date'
import { columnDue, dropPatch, dueGroup, heatLevel, quadrantOf } from '../src/utils/plan'
import { parseQuickAdd } from '../src/utils/quickAdd'

const today = '2026-12-13' // a Sunday
const now = new Date(2026, 11, 13, 12)

describe('date groups', () => {
  it('uses the API.md boundaries', () => {
    const g = (d: string | null) => dueGroup(d, today)
    expect([g('2026-12-12'), g(today), g('2026-12-14'), g('2026-12-20'), g('2026-12-21'), g(null)]).toEqual([
      'overdue', 'today', 'next7', 'next7', 'later', 'later',
    ])
  })
  it('gives dropped cards a date of the column', () => {
    for (const c of ['today', 'next7', 'later'] as const) expect(dueGroup(columnDue(c, today)!, today)).toBe(c)
    expect(columnDue('next7', today)).toBe('2026-12-14')
    expect(columnDue('overdue', today)).toBeUndefined()
  })
  it('counts days across months', () => {
    expect(addDaysISO('2026-12-30', 3)).toBe('2027-01-02')
    expect(daysBetween('2026-12-30', '2027-01-02')).toBe(3)
  })
})

describe('matrix', () => {
  const t = (important: boolean, urgency: number, due: string | null) => ({ important, urgency, due })
  it('places todos', () => {
    expect(quadrantOf(t(true, 1, '2026-12-16'), today)).toBe('do')
    expect(quadrantOf(t(true, 2, '2026-12-17'), today)).toBe('schedule')
    expect(quadrantOf(t(false, 3, null), today)).toBe('quick')
    expect(quadrantOf(t(false, 2, null), today)).toBe('drop')
  })
  it('changes only what a drop needs', () => {
    expect(dropPatch(t(false, 1, null), 'do', today)).toEqual({ important: true, urgency: 3 })
    expect(dropPatch(t(true, 4, null), 'drop', today)).toEqual({ important: false, urgency: 2 })
    expect(dropPatch(t(true, 1, today), 'quick', today)).toEqual({ important: false })
    expect(dropPatch(t(true, 4, null), 'do', today)).toEqual({})
  })
  it('keeps a todo due soon urgent', () => {
    const todo = t(true, 4, today)
    expect(quadrantOf({ ...todo, ...dropPatch(todo, 'schedule', today) }, today)).toBe('do')
  })
  it('has five heat levels', () => expect([0, 1, 2, 3, 4, 5, 9].map(heatLevel)).toEqual([0, 1, 2, 3, 3, 4, 4]))
})

describe('recurrence text', () => {
  it('formats and parses back', () => {
    for (const r of ['1d', '1w', '1m', '1y', '3d', '2w']) expect(parseRecurrence(formatRecurrence(r))).toEqual({ ok: true, value: r })
    expect(parseRecurrence('does not repeat')).toEqual({ ok: true, value: null })
    expect(parseRecurrence('every 0 days').ok).toBe(false)
  })
})

describe('quick add', () => {
  const p = (s: string) => parseQuickAdd(s, now)
  it('reads the design example', () => {
    expect(p('call dentist tomorrow, high priority')).toEqual({ label: 'call dentist', due: '2026-12-14', urgency: 3 })
  })
  it('reads every field in any order', () => {
    expect(p('Water plants ~30m every 3 days on friday critical urgency')).toEqual({
      label: 'Water plants', effort: 30, recurrence: '3d', due: '2026-12-18', urgency: 4,
    })
    expect(p('Ship it in 2 weeks').due).toBe('2026-12-27')
    expect(p('Rest next sunday').due).toBe('2026-12-20')
  })
  it('leaves words inside the label alone', () => {
    for (const s of ['write weekly report', 'high priority list', 'tomorrow', 'Pay 2026-13-45', 'buy 30m cable', 'birthday'])
      expect(p(s)).toEqual({ label: s })
  })
})
