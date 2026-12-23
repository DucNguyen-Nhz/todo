import { describe, expect, it } from 'vitest'
import { ApiClient, ApiError } from '../src/api/client'

const respond = (status: number, body?: unknown, raw?: string) => async () =>
  new Response(raw ?? (body === undefined ? null : JSON.stringify(body)), { status })

describe('ApiClient', () => {
  it('parses contract error bodies', async () => {
    const c = new ApiClient('/api/v1', respond(409, { error: { code: 'conflict', message: 'cycle' } }))
    const err = await c.moveTodo(1, { parent_id: 2, position: 0 }).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 409, code: 'conflict', message: 'cycle' })
  })
  it('maps network failures and proxy 502 to unreachable', async () => {
    const down = new ApiClient('/api/v1', async () => {
      throw new TypeError('Failed to fetch')
    })
    expect((await down.listWorkspaces().catch((e) => e)).unreachable).toBe(true)
    const proxy = new ApiClient('/api/v1', respond(502, undefined, ''))
    expect((await proxy.listWorkspaces().catch((e) => e)).unreachable).toBe(true)
  })
  it('handles 204 and builds query strings', async () => {
    const urls: string[] = []
    const c = new ApiClient('/api/v1', async (input) => {
      urls.push(String(input))
      return new Response(urls.length === 1 ? null : '[]', { status: urls.length === 1 ? 204 : 200 })
    })
    await expect(c.deleteTodo(3)).resolves.toBeUndefined()
    await c.listTodos(5, { sort: 'due', q: 'pa y' })
    expect(urls).toEqual(['/api/v1/todos/3', '/api/v1/workspaces/5/todos?sort=due&q=pa+y'])
  })
})
