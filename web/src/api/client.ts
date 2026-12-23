import type {
  ApiErrorBody,
  ApiErrorCode,
  Completion,
  ID,
  MoveBody,
  ReportPoint,
  ReportRange,
  ReportSummary,
  ReportWorkspace,
  Todo,
  TodoCreate,
  TodoPatch,
  TodoQuery,
  Workspace,
  WorkspaceCreate,
  WorkspacePatch,
} from './types'

export const API_BASE: string = (import.meta.env?.VITE_API_URL || '/api/v1').replace(/\/+$/, '')

declare const __API_PROXY_TARGET__: string | undefined

function hostOf(url: string): string {
  try {
    return new URL(url).host
  } catch {
    return url
  }
}

/** Human-readable backend location for status bar / toasts (e.g. `localhost:8000`). */
export const API_HOST: string = /^https?:\/\//.test(API_BASE)
  ? hostOf(API_BASE)
  : typeof __API_PROXY_TARGET__ === 'string'
    ? hostOf(__API_PROXY_TARGET__)
    : (globalThis.location?.host ?? 'localhost')

export class ApiError extends Error {
  readonly status: number
  readonly code: ApiErrorCode

  constructor(status: number, code: ApiErrorCode, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }

  /** True when the backend could not be reached at all (network down / proxy failure). */
  get unreachable(): boolean {
    return this.code === 'unreachable'
  }
}

function isErrorBody(x: unknown): x is ApiErrorBody {
  if (!x || typeof x !== 'object') return false
  const e = (x as { error?: unknown }).error
  return !!e && typeof e === 'object' && typeof (e as { message?: unknown }).message === 'string'
}

/** IANA name of the local zone; decides day boundaries on the server. */
const tz = () => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'

function rangeQuery(r: ReportRange, extra: Record<string, string> = {}): string {
  const params = new URLSearchParams({ from: r.from, to: r.to, tz: tz(), ...extra })
  if (r.workspace_id !== undefined) params.set('workspace_id', String(r.workspace_id))
  return params.toString()
}

type FetchFn = typeof fetch

export class ApiClient {
  constructor(
    readonly base: string = API_BASE,
    private readonly fetchFn: FetchFn = (...args) => globalThis.fetch(...args),
  ) {}

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    let res: Response
    try {
      res = await this.fetchFn(this.base + path, {
        method,
        headers: body !== undefined ? { 'Content-Type': 'application/json', Accept: 'application/json' } : { Accept: 'application/json' },
        body: body !== undefined ? JSON.stringify(body) : undefined,
      })
    } catch (e) {
      throw new ApiError(0, 'unreachable', e instanceof Error ? e.message : 'network error')
    }

    if (res.status === 204) return undefined as T

    const text = await res.text()
    let data: unknown = undefined
    if (text) {
      try {
        data = JSON.parse(text)
      } catch {
        data = undefined
      }
    }

    if (!res.ok) {
      if (isErrorBody(data)) {
        throw new ApiError(res.status, data.error.code || 'internal', data.error.message)
      }
      // No contract-shaped body: a dev proxy / gateway failing to reach the backend.
      if (res.status >= 502 || (res.status === 500 && !text)) {
        throw new ApiError(res.status, 'unreachable', `backend unreachable (HTTP ${res.status})`)
      }
      throw new ApiError(res.status, res.status === 404 ? 'not_found' : 'internal', text || res.statusText || `HTTP ${res.status}`)
    }
    if (data === undefined && text) {
      throw new ApiError(res.status, 'internal', 'invalid JSON in response')
    }
    return data as T
  }

  // ---- workspaces ----
  listWorkspaces(): Promise<Workspace[]> {
    return this.request('GET', '/workspaces')
  }
  createWorkspace(body: WorkspaceCreate): Promise<Workspace> {
    return this.request('POST', '/workspaces', body)
  }
  updateWorkspace(id: ID, body: WorkspacePatch): Promise<Workspace> {
    return this.request('PATCH', `/workspaces/${id}`, body)
  }
  deleteWorkspace(id: ID): Promise<void> {
    return this.request('DELETE', `/workspaces/${id}`)
  }
  moveWorkspace(id: ID, body: MoveBody): Promise<Workspace> {
    return this.request('POST', `/workspaces/${id}/move`, body)
  }

  // ---- todos ----
  listTodos(workspaceId: ID, query: TodoQuery = {}): Promise<Todo[]> {
    const params = new URLSearchParams()
    if (query.sort && query.sort !== 'position') params.set('sort', query.sort)
    if (query.q) params.set('q', query.q)
    if (query.done_since) params.set('done_since', query.done_since)
    const qs = params.toString()
    return this.request('GET', `/workspaces/${workspaceId}/todos${qs ? `?${qs}` : ''}`)
  }
  /** Open todos of every workspace, by due date (none last), then urgency. */
  listOpenTodos(): Promise<Todo[]> {
    return this.request('GET', '/todos?done=false')
  }
  createTodo(body: TodoCreate): Promise<Todo> {
    return this.request('POST', '/todos', body)
  }
  updateTodo(id: ID, body: TodoPatch): Promise<Todo> {
    return this.request('PATCH', `/todos/${id}?tz=${encodeURIComponent(tz())}`, body)
  }
  deleteTodo(id: ID): Promise<void> {
    return this.request('DELETE', `/todos/${id}`)
  }
  toggleTodo(id: ID): Promise<Todo> {
    return this.request('POST', `/todos/${id}/toggle?tz=${encodeURIComponent(tz())}`)
  }
  moveTodo(id: ID, body: MoveBody): Promise<Todo> {
    return this.request('POST', `/todos/${id}/move`, body)
  }

  // ---- events and reports ----
  /** Completions newest first; pass `next_cursor` back for the next page. */
  listCompletions(range: ReportRange, cursor?: string): Promise<{ items: Completion[]; next_cursor: string | null }> {
    const extra: Record<string, string> = { kind: 'completed', exclude_reopened: 'true' }
    if (cursor) extra.cursor = cursor
    return this.request('GET', `/events?${rangeQuery(range, extra)}`)
  }
  reopen(eventId: ID): Promise<Todo> {
    return this.request('POST', `/events/${eventId}/reopen`)
  }
  reportSummary(range: ReportRange): Promise<ReportSummary> {
    return this.request('GET', `/reports/summary?${rangeQuery(range)}`)
  }
  reportDays(range: ReportRange): Promise<{ points: ReportPoint[] }> {
    return this.request('GET', `/reports/timeseries?${rangeQuery(range)}`)
  }
  reportWorkspaces(range: ReportRange): Promise<ReportWorkspace[]> {
    return this.request('GET', `/reports/workspaces?${rangeQuery(range)}`)
  }
}

export const api = new ApiClient()
