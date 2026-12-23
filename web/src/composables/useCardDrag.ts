// Dragging cards between the boxes of the matrix or the columns of the board.
import { ref } from 'vue'
import type { Todo } from '../api/types'
import { useTodosStore } from '../stores/todos'

export function useCardDrag<Target extends string>(drop: (todo: Todo, to: Target) => unknown) {
  const todos = useTodosStore()
  const dragging = ref<number | null>(null)
  const over = ref<Target | null>(null)

  function onDragStart(ev: DragEvent, id: number) {
    dragging.value = id
    ev.dataTransfer?.setData('text/plain', String(id)) // Firefox needs data to start a drag
  }
  function endDrag() {
    dragging.value = null
    over.value = null
  }
  function onDrop(to: Target) {
    const todo = todos.items.find((t) => t.id === dragging.value)
    endDrag()
    if (!todo) return
    todos.setCursor(todo.id)
    void drop(todo, to)
  }
  return { dragging, over, onDragStart, endDrag, onDrop }
}
