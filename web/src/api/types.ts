// Types mirroring API.md (REST contract v1).

export type ID = number
/** ISO-8601 UTC datetime, e.g. 2026-12-13T10:20:00Z */
export type DateTime = string
/** ISO date YYYY-MM-DD */
export type ISODate = string

export interface Workspace {
  id: ID
  label: string
  parent_id: ID | null
  icon: WorkspaceIcon | null
  position: number
  created_at: DateTime
}

export const WORKSPACE_ICONS = ['home', 'heart', 'code', 'people', 'star', 'book', 'cart', 'folder'] as const
export type WorkspaceIcon = (typeof WORKSPACE_ICONS)[number]

export type Urgency = 1 | 2 | 3 | 4

export interface Todo {
  id: ID
  workspace_id: ID
  parent_id: ID | null
  label: string
  done: boolean
  due: ISODate | null
  urgency: number
  important: boolean
  /** minutes */
  effort: number | null
  /** ^\d+[dwmy]$ */
  recurrence: string | null
  notes: string
  /** null for open and for recurring todos */
  completed_at: DateTime | null
  position: number
  created_at: DateTime
  updated_at: DateTime
}

export interface WorkspaceCreate {
  label: string
  parent_id?: ID | null
}
export interface WorkspacePatch {
  label?: string
  icon?: WorkspaceIcon | null
}

export interface TodoCreate {
  workspace_id: ID
  label: string
  parent_id?: ID | null
  due?: ISODate | null
  urgency?: number
  important?: boolean
  effort?: number | null
  recurrence?: string | null
  notes?: string
}
export interface TodoPatch {
  label?: string
  done?: boolean
  due?: ISODate | null
  urgency?: number
  important?: boolean
  effort?: number | null
  recurrence?: string | null
  notes?: string
}

export interface MoveBody {
  parent_id: ID | null
  position: number
}

export const SORT_KEYS = ['position', 'due', 'urgency', 'label', 'created'] as const
export type SortKey = (typeof SORT_KEYS)[number]

export interface TodoQuery {
  sort?: SortKey
  q?: string
  /** leaves out top-level todos that were finished, subtasks included, before this time */
  done_since?: DateTime
}

/** A `completed` event. */
export interface Completion {
  id: ID
  todo_id: ID
  workspace_id: ID
  label: string
  at: DateTime
  data: {
    due: ISODate | null
    effort: number | null
    on_time: boolean
    recurring: boolean
    next_due: ISODate | null
    recurrence: string | null
    parent_label: string | null
  }
}

/** Common report parameters; the client adds the time zone. */
export interface ReportRange {
  from: ISODate
  to: ISODate
  workspace_id?: ID
}

export interface ReportSummary {
  created: number
  completed: number
  completed_on_time: number
  effort_completed_minutes: number
  open_now: number
  overdue_now: number
  effort_open_minutes: number
  current_streak_days: number
}

export interface ReportPoint {
  start: ISODate
  created: number
  completed: number
  effort_completed_minutes: number
}

export interface ReportWorkspace {
  workspace_id: ID
  label: string
  open_now: number
  completed: number
}

export type ApiErrorCode =
  | 'invalid_request'
  | 'not_found'
  | 'conflict'
  | 'internal'
  /** client-side: server could not be reached */
  | 'unreachable'
  | (string & {})

export interface ApiErrorBody {
  error: { code: ApiErrorCode; message: string }
}
