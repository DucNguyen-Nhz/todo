import { describe, expect, it } from 'vitest'
import { formatDue, formatEffort, fromISODate, isOverdue, parseDue, parseEffort, parseRecurrence, todayISO } from '../src/utils/date'

const now = new Date(2026, 11, 13, 16, 52) // Sun 13 Dec 2026 local

describe('parseDue', () => {
  it('accepts ISO dates', () => {
    expect(parseDue('2026-12-20', now)).toEqual({ ok: true, value: '2026-12-20' })
  })
  it('rejects invalid calendar dates and junk', () => {
    expect(parseDue('2026-02-30', now).ok).toBe(false)
    expect(parseDue('2026-1-5', now).ok).toBe(false)
    expect(parseDue('next week', now).ok).toBe(false)
    expect(parseDue('+3x', now).ok).toBe(false)
  })
  it('today / tomorrow (case-insensitive, trimmed)', () => {
    expect(parseDue('today', now)).toEqual({ ok: true, value: '2026-12-13' })
    expect(parseDue('  Tomorrow ', now)).toEqual({ ok: true, value: '2026-12-14' })
  })
  it('+Nd / +Nw across month/year boundaries', () => {
    expect(parseDue('+3d', now)).toEqual({ ok: true, value: '2026-12-16' })
    expect(parseDue('+20d', now)).toEqual({ ok: true, value: '2027-01-02' })
    expect(parseDue('+2w', now)).toEqual({ ok: true, value: '2026-12-27' })
    expect(parseDue('+0d', now)).toEqual({ ok: true, value: '2026-12-13' })
  })
  it('empty clears', () => {
    expect(parseDue('', now)).toEqual({ ok: true, value: null })
    expect(parseDue('   ', now)).toEqual({ ok: true, value: null })
  })
})

describe('isOverdue', () => {
  it('strictly before today', () => {
    expect(isOverdue('2026-12-12', now)).toBe(true)
    expect(isOverdue('2026-12-13', now)).toBe(false)
    expect(isOverdue('2027-01-01', now)).toBe(false)
    expect(isOverdue(null, now)).toBe(false)
  })
})

describe('formatDue', () => {
  it('formats short day month', () => {
    expect(formatDue('2026-12-12', now)).toBe('12 Dec')
    expect(formatDue('2027-01-08', now)).toBe('8 Jan')
  })
  it('adds year when far away', () => {
    expect(formatDue('2028-03-01', now)).toBe('1 Mar 2028')
  })
  it('dash for null', () => {
    expect(formatDue(null, now)).toBe('—')
  })
})

describe('todayISO / fromISODate', () => {
  it('round trips', () => {
    expect(todayISO(now)).toBe('2026-12-13')
    expect(fromISODate('2026-12-13')!.getDate()).toBe(13)
    expect(fromISODate('nope')).toBeNull()
  })
})

describe('effort', () => {
  it('parses forms', () => {
    expect(parseEffort('30m')).toEqual({ ok: true, value: 30 })
    expect(parseEffort('1h')).toEqual({ ok: true, value: 60 })
    expect(parseEffort('1h30m')).toEqual({ ok: true, value: 90 })
    expect(parseEffort('1H 15M')).toEqual({ ok: true, value: 75 })
    expect(parseEffort('45')).toEqual({ ok: true, value: 45 })
    expect(parseEffort('')).toEqual({ ok: true, value: null })
  })
  it('rejects junk', () => {
    expect(parseEffort('h').ok).toBe(false)
    expect(parseEffort('1.5h').ok).toBe(false)
    expect(parseEffort('30s').ok).toBe(false)
  })
  it('formats', () => {
    expect(formatEffort(30)).toBe('30m')
    expect(formatEffort(60)).toBe('1h')
    expect(formatEffort(90)).toBe('1h30m')
    expect(formatEffort(480)).toBe('8h')
    expect(formatEffort(0)).toBe('0m')
    expect(formatEffort(null)).toBe('')
  })
  it('round trips', () => {
    for (const m of [5, 60, 95, 600]) {
      const r = parseEffort(formatEffort(m))
      expect(r).toEqual({ ok: true, value: m })
    }
  })
})

describe('parseRecurrence', () => {
  it('accepts N[dwmy]', () => {
    expect(parseRecurrence('1d')).toEqual({ ok: true, value: '1d' })
    expect(parseRecurrence(' 2W ')).toEqual({ ok: true, value: '2w' })
    expect(parseRecurrence('1y')).toEqual({ ok: true, value: '1y' })
  })
  it('rejects zero and junk, empty clears', () => {
    expect(parseRecurrence('0d').ok).toBe(false)
    expect(parseRecurrence('fortnightly').ok).toBe(false)
    expect(parseRecurrence('')).toEqual({ ok: true, value: null })
  })
})
