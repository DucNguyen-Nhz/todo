import { describe, expect, it } from 'vitest'
import { GLOBAL_VIEWS, WORKSPACE_VIEWS, isGlobalView, parseViewHash, viewHash } from '../src/utils/view'

describe('view hashes', () => {
  it('round-trips every view', () => {
    for (const v of [...WORKSPACE_VIEWS, ...GLOBAL_VIEWS]) expect(parseViewHash(viewHash(v))).toBe(v)
  })
  it('falls back to the list', () => {
    for (const h of ['', '#', '#/', '#/nope', '#/constructor']) expect(parseViewHash(h)).toBe('list')
  })
  it('separates global from workspace views', () => {
    expect(GLOBAL_VIEWS.every(isGlobalView)).toBe(true)
    expect(WORKSPACE_VIEWS.some(isGlobalView)).toBe(false)
  })
})
