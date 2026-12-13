from src.todo.tui.app import TodoApp
from src.todo.dto.database import DBConfig
from src.todo.services.database import SQLite3DB
from src.todo.repository.tasks import TaskRepository
from src.todo.repository.groups import GroupRepository
from src.todo.services.migrations import migrate


if __name__ == "__main__":
    
    db = SQLite3DB(path='test.db')
    conn = db.connection.connection
    if conn is not None:
        migrate(conn)

    group_repo = GroupRepository(db)
    task_repo = TaskRepository(db)

    app = TodoApp(task_repo, group_repo)
    app.run()

