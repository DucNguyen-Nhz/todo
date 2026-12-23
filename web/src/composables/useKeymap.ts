// Single global keydown dispatcher implementing the API.md keymap (minus `q`).
import { onBeforeUnmount, onMounted } from 'vue'
import { useUiStore } from '../stores/ui'
import { shortcut } from '../utils/platform'
import type { View } from '../utils/view'
import { useCommands } from './useCommands'

type Handler = () => unknown

export interface KeyBinding {
  keys: string[]
  desc: string
}

/** Displayed in the help overlay; mirrors API.md. */
export const KEY_HELP: KeyBinding[] = [
  { keys: ['j', 'k'], desc: 'move' },
  { keys: ['a', 'A'], desc: 'add / add child' },
  { keys: ['g', 'G'], desc: 'top / bottom' },
  { keys: ['x'], desc: 'delete' },
  { keys: ['h', 'l'], desc: 'fold / unfold' },
  { keys: ['space'], desc: 'toggle done' },
  { keys: ['z'], desc: 'toggle fold' },
  { keys: ['+', '-'], desc: 'urgency' },
  { keys: ['tab'], desc: 'switch pane' },
  { keys: ['>', '<'], desc: 'indent / dedent' },
  { keys: ['J', 'K'], desc: 'move item' },
  { keys: ['s'], desc: 'cycle sort' },
  { keys: ['i', 'd', 'e', 'r'], desc: 'edit label/due/effort/recur' },
  { keys: ['/'], desc: 'search' },
  { keys: ['enter'], desc: 'open workspace / details' },
  { keys: ['m'], desc: 'important (matrix)' },
  { keys: ['u'], desc: 'reopen last done today' },
  { keys: ['1', '2'], desc: 'summary / tracker' },
  { keys: [shortcut('K')], desc: 'quick search' },
  { keys: ['?'], desc: 'help' },
]

function isTextField(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false
  return el.isContentEditable || el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT'
}

function isActivatable(el: EventTarget | null): boolean {
  return el instanceof HTMLElement && (el.tagName === 'BUTTON' || el.tagName === 'A')
}

function inPane(el: EventTarget | null): boolean {
  return el instanceof HTMLElement && !!el.closest('[data-pane]')
}

export function useKeymap() {
  const ui = useUiStore()
  const cmd = useCommands()

  const normal: Record<string, Handler> = {
    j: () => cmd.moveCursor(1),
    ArrowDown: () => cmd.moveCursor(1),
    k: () => cmd.moveCursor(-1),
    ArrowUp: () => cmd.moveCursor(-1),
    g: () => cmd.top(),
    Home: () => cmd.top(),
    G: () => cmd.bottom(),
    End: () => cmd.bottom(),
    h: () => cmd.collapse(),
    ArrowLeft: () => cmd.collapse(),
    l: () => (ui.pane === 'workspaces' ? (cmd.expand(), cmd.openWorkspace()) : cmd.expand()),
    ArrowRight: () => (ui.pane === 'workspaces' ? (cmd.expand(), cmd.openWorkspace()) : cmd.expand()),
    Enter: () => (ui.pane === 'workspaces' ? cmd.openWorkspace(undefined, true) : ui.setDetails(true)),
    z: () => cmd.toggleFold(),
    Tab: () => cmd.switchPane(),
    a: () => cmd.add(false),
    A: () => cmd.add(true),
    x: () => cmd.remove(),
    ' ': () => cmd.toggleDone(),
    c: () => cmd.toggleDone(),
    '+': () => cmd.urgency(1),
    '=': () => cmd.urgency(1),
    '-': () => cmd.urgency(-1),
    J: () => cmd.move('shift-down'),
    K: () => cmd.move('shift-up'),
    '>': () => cmd.move('indent'),
    '<': () => cmd.move('dedent'),
    i: () => cmd.startEdit('label'),
    d: () => cmd.startEdit('due'),
    e: () => cmd.startEdit('effort'),
    r: () => cmd.startEdit('recurrence'),
    m: () => cmd.toggleImportant(),
    u: () => cmd.reopen(),
    '/': () => cmd.startSearch(),
    s: () => cmd.cycleSort(),
    '?': () => cmd.toggleHelp(true),
    '1': () => cmd.showView('summary'),
    '2': () => cmd.showView('tracker'),
  }
  /** Todo keys per view. The list takes every key except `m`, whose effect it does not show. */
  const anyView = ['1', '2', '?', 'Tab', 'u']
  const cardKeys = [...anyView, 'j', 'k', 'g', 'G', 'ArrowDown', 'ArrowUp', 'Home', 'End', ' ', 'c', '+', '=', '-', 'x', 'Enter']
  const viewKeys: Partial<Record<View, Set<string>>> = {
    board: new Set([...cardKeys, '/']),
    matrix: new Set([...cardKeys, 'm']),
    summary: new Set(anyView),
    tracker: new Set(anyView),
  }

  const pending: string[] = []

  /** Replays keys typed while an edit was being saved. */
  function replay() {
    const keys = pending.splice(0)
    for (const k of keys) {
      if (ui.mode === 'insert' && ui.edit && !ui.edit.busy && k.length === 1) {
        ui.edit.value += k
        continue
      }
      onKeydown(new KeyboardEvent('keydown', { key: k }))
    }
  }

  function onKeydown(ev: KeyboardEvent) {
    if ((ev.metaKey || ev.ctrlKey) && !ev.altKey && !ev.shiftKey && ev.key.toLowerCase() === 'k') {
      ev.preventDefault()
      cmd.openQuickSearch()
      return
    }
    if (ev.isComposing || ev.ctrlKey || ev.metaKey || ev.altKey) return
    const key = ev.key

    // Overlays first.
    if (ui.quickSearchOpen || ui.quickAddOpen) {
      if (key === 'Escape') {
        ev.preventDefault()
        if (ui.quickSearchOpen) cmd.closeQuickSearch()
        else cmd.toggleQuickAdd(false)
      }
      return
    }
    if (ui.confirm) {
      if (key === 'y' || key === 'Y') {
        ev.preventDefault()
        void cmd.confirmYes()
      } else if (key === 'n' || key === 'N' || key === 'Escape') {
        ev.preventDefault()
        cmd.confirmNo()
      }
      return // Enter / Tab act natively on the dialog buttons
    }
    if (ui.helpOpen) {
      if (key === 'Escape' || key === '?' || key === 'q') {
        ev.preventDefault()
        cmd.toggleHelp(false)
      }
      return
    }

    if (ui.mode === 'insert') {
      if (ui.edit?.busy) {
        // Saving: buffer keystrokes and replay them once the save settles.
        if (key.length === 1 || key === 'Enter' || key === 'Escape' || key === 'Tab') {
          ev.preventDefault()
          pending.push(key)
        }
        return
      }
      if (key === 'Enter') {
        ev.preventDefault()
        void cmd.commitEdit().then(replay)
      } else if (key === 'Escape') {
        ev.preventDefault()
        cmd.cancelEdit()
      }
      return
    }
    if (ui.mode === 'search') {
      if (key === 'Enter') {
        ev.preventDefault()
        cmd.keepSearch()
      } else if (key === 'Escape') {
        ev.preventDefault()
        cmd.clearSearch()
      }
      return
    }

    // NORMAL mode: let text fields and focused controls outside the panes behave natively.
    const target = ev.target
    if (isTextField(target)) return
    if ((key === 'Enter' || key === ' ') && isActivatable(target)) return
    if (key === 'Tab') {
      if (ev.shiftKey) return // shift+tab escapes to header/footer controls
      if (isActivatable(target) && !inPane(target)) return
    }

    if (ui.pane === 'todos') {
      const allowed = viewKeys[ui.view]
      if (allowed && key === 'a') {
        ev.preventDefault()
        cmd.toggleQuickAdd(true)
        return
      }
      if (allowed ? !allowed.has(key) : key === 'm') return // never act on a hidden list
    }

    const handler = normal[key]
    if (!handler) return
    ev.preventDefault()
    void handler()
  }

  onMounted(() => window.addEventListener('keydown', onKeydown))
  onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))

  return { onKeydown }
}
