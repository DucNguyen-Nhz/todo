from dataclasses import asdict
from typing import List

from src.todo.dto.database import Database, DBConnection, Repository
from src.todo.dto.task import Task

_INSERT = "INSERT INTO tasks (label, duedate) VALUES (?, ?)"

_COLUMNS = "id, label, duedate, priority, parent, created_at"

_GET = f"SELECT {_COLUMNS} FROM tasks WHERE id = ?"

_LIST = f"SELECT {_COLUMNS} FROM tasks ORDER BY created_at"

_UPDATE = "UPDATE tasks SET label = ?, duedate = ?, priority = ?, parent = ? WHERE id = ?"

_DELETE = "DELETE FROM tasks WHERE id = ?"

def _to_tuple(entry: Task) -> tuple:
    return (entry.label, entry.duedate) 

def _from_row(row: tuple) -> Task:
    return Task(*row)

class TaskRepository(Repository[Task]):

    def __init__(self, database: Database):
        self._database = database

    @property
    def database(self) -> Database:
        return self._database


    def add(self, entry: Task | List[Task]):
        try:
            if isinstance(entry, list):
                self.database.executemany(_INSERT, [_to_tuple(item) for item in entry])
            else:
                self.database.execute(_INSERT, _to_tuple(entry))

            self.database.commit()

        except Exception as e:
            raise

    def update(self, entry: Task):
        
        if entry.id is None:
            raise ValueError(f'No id found for task {asdict(entry)}')
            
        self.database.execute(
            _UPDATE,
            (entry.label, entry.duedate, entry.priority, entry.parent, entry.id)
        )
        self.database.commit()


    def delete(self, entry: Task):
        try:
            if entry.id is None:
                raise ValueError(f'No id found for task: {asdict(entry)}')

            self.database.execute(_DELETE, (entry.id,))
            self.database.commit()
        except Exception as e:
            raise


    def get(self, id: str | int | None) -> Task:
        if id is None:
            raise ValueError('No id was given')

        row = self.database.execute(_GET, (id,)).fetchone()
        if row is None:
            raise LookupError(f'No task found with id: {id}')

        return _from_row(row)

    def get_list(self) -> List[Task]:
        rows = self.database.execute(_LIST, ()).fetchall()
        return [_from_row(row) for row in rows]
