from datetime import datetime
import os
from src.todo.dto.database import DBConfig
from src.todo.dto.task import Task
from src.todo.services.database import SQLite3DB
from src.todo.repository.tasks import TaskRepository
from src.todo.services.migrations import migrate

def main():
    db = SQLite3DB(path='test.db')
    conn = db.connection.connection
    if conn is not None:
        migrate(conn)
    repo = TaskRepository(db)

    tasklist = repo.get_list()
    print(tasklist)
    task = Task(
        label="Test task",
        duedate=datetime.now(),
            priority=1
    )
    repo.add(task)
    tasklist = repo.get_list()
    print(tasklist)


if __name__ == "__main__":
    main()
