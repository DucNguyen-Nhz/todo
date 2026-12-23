import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { todayISO } from '../utils/date'
import { parseViewHash, viewHash, type View } from '../utils/view'

export type Mode = 'normal' | 'insert' | 'search'
export type Pane = 'workspaces' | 'todos'
export type EditField = 'label' | 'due' | 'effort' | 'recurrence'
export type ToastKind = 'error' | 'success' | 'info'

export interface Toast {
  id: number
  kind: ToastKind
  title: string
  detail?: string
}

export interface EditState {
  pane: Pane
  /** item id, or DRAFT_ID for a not-yet-created item */
  id: number
  field: EditField
  value: string
  busy: boolean
}

export interface ConfirmState {
  title: string
  detail?: string
  onYes: () => void | Promise<void>
}

export const DRAFT_ID = -1
const TOAST_MS = 5000
const NARROW_QUERY = '(max-width: 699px)'
const DETAILS_FIT_QUERY = '(min-width: 1100px)'

export const useUiStore = defineStore('ui', () => {
  const mode = ref<Mode>('normal')
  const pane = ref<Pane>('todos')
  const view = ref<View>(parseViewHash(globalThis.location?.hash ?? ''))
  const toasts = ref<Toast[]>([])
  const helpOpen = ref(false)
  const quickSearchOpen = ref(false)
  /** details column of the list view; starts open only where it does not cover the list */
  const detailsOpen = ref(globalThis.matchMedia?.(DETAILS_FIT_QUERY).matches ?? false)
  /** details column of board and matrix: opened by picking a card, closed again by leaving the view */
  const cardDetailsOpen = ref(false)
  const quickAddOpen = ref(false)
  /** workspace quick add saves to; null = the open one */
  const quickAddTo = ref<number | null>(null)
  /** local date; moves on at midnight */
  const today = ref(todayISO())
  const confirm = ref<ConfirmState | null>(null)
  const edit = ref<EditState | null>(null)
  /** pane the search box is currently filtering */
  const searchPane = ref<Pane>('todos')
  /** null = unknown (no request finished yet) */
  const connected = ref<boolean | null>(null)
  const narrow = ref(false)

  let toastSeq = 0
  const timers = new Map<number, ReturnType<typeof setTimeout>>()

  function dismissToast(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id)
    const t = timers.get(id)
    if (t) clearTimeout(t)
    timers.delete(id)
  }

  function toast(kind: ToastKind, title: string, detail?: string) {
    // De-duplicate: re-arm an identical visible toast instead of stacking it.
    const existing = toasts.value.find((t) => t.kind === kind && t.title === title && t.detail === detail)
    const id = existing ? existing.id : ++toastSeq
    if (!existing) toasts.value = [...toasts.value.slice(-3), { id, kind, title, detail }]
    const prev = timers.get(id)
    if (prev) clearTimeout(prev)
    timers.set(
      id,
      setTimeout(() => dismissToast(id), TOAST_MS),
    )
  }

  const overlayOpen = computed(() => helpOpen.value || quickSearchOpen.value || quickAddOpen.value || confirm.value !== null)

  /** Sets the view and its URL hash. Callers that may leave an open edit use the showView command. */
  function setView(v: View) {
    if (v !== view.value) cardDetailsOpen.value = false
    view.value = v
    if (parseViewHash(location.hash) !== v) location.hash = viewHash(v)
  }

  const detailsShown = computed(() => (view.value === 'list' ? detailsOpen.value : cardDetailsOpen.value))
  function setDetails(open: boolean) {
    if (view.value === 'list') detailsOpen.value = open
    else cardDetailsOpen.value = open
  }

  function setPane(p: Pane) {
    pane.value = p
  }
  function togglePane() {
    pane.value = pane.value === 'todos' ? 'workspaces' : 'todos'
  }

  function initNarrow() {
    if (typeof window === 'undefined' || !window.matchMedia) return
    const mq = window.matchMedia(NARROW_QUERY)
    narrow.value = mq.matches
    mq.addEventListener('change', (e) => (narrow.value = e.matches))
  }

  return {
    mode,
    pane,
    view,
    toasts,
    helpOpen,
    quickSearchOpen,
    detailsShown,
    quickAddOpen,
    quickAddTo,
    today,
    confirm,
    edit,
    searchPane,
    connected,
    narrow,
    overlayOpen,
    toast,
    dismissToast,
    setView,
    setDetails,
    setPane,
    togglePane,
    initNarrow,
  }
})
