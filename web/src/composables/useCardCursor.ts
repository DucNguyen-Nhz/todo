// Cards of the board and the matrix: the list's cursor, kept in view, and click to open the details.
import { nextTick, watch } from 'vue'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'
import { useCommands } from './useCommands'

export function useCardCursor() {
  const ui = useUiStore()
  const todos = useTodosStore()
  const cmd = useCommands()
  const cardId = (id: number) => `todo-card-${id}`

  watch(
    () => todos.cursorId,
    (id) => {
      if (id !== null) void nextTick(() => document.getElementById(cardId(id))?.scrollIntoView({ block: 'nearest', inline: 'nearest' }))
    },
  )
  function select(id: number) {
    todos.setCursor(id)
    ui.setDetails(true)
    cmd.focusPane('todos')
  }
  return { cardId, select }
}
