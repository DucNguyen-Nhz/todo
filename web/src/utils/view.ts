// Views and their URL hashes (`#/board`). No router: five flat views, no params.

/** Views of the open workspace. */
export const WORKSPACE_VIEWS = ['list', 'board', 'matrix'] as const
/** Views across all workspaces. */
export const GLOBAL_VIEWS = ['summary', 'tracker'] as const

export type WorkspaceView = (typeof WORKSPACE_VIEWS)[number]
export type GlobalView = (typeof GLOBAL_VIEWS)[number]
export type View = WorkspaceView | GlobalView

const ALL: readonly string[] = [...WORKSPACE_VIEWS, ...GLOBAL_VIEWS]

export function isGlobalView(v: View): v is GlobalView {
  return (GLOBAL_VIEWS as readonly string[]).includes(v)
}

/** Unknown or empty hash falls back to the list. */
export function parseViewHash(hash: string): View {
  const name = hash.replace(/^#\/?/, '')
  return ALL.includes(name) ? (name as View) : 'list'
}

export function viewHash(v: View): string {
  return `#/${v}`
}
