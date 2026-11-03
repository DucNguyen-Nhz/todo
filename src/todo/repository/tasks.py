from dataclasses import asdict
from typing import List

from src.todo.dto.database import Database, DBConnection, Repository
from src.todo.dto.task import Task

_INSERT = "INSERT INTO tasks (label, duedate) VALUES (?, ?)"

_GET = "SELECT id, label, duedate, parent FROM tasks WHERE id = ?" 

_LIST = "SELECT id, label, duedate, parent FROM tasks ORDER BY created_at"

_DELETE = "DELETE FROM tasks WHERE id = ?"

def _to_tuple(entry: Task) -> tuple:
    return (entry.label, entry.duedate) 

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

        except Exception as e:
            raise

    def update(self, entry: Task):
        ...


    def delete(self, entry: Task):
        try:
            if entry.id is None:
                raise ValueError(f'No id found for task: {asdict(entry)}')

            self.database.execute(_DELETE, (entry.id,))
        except Exception as e:
            raise


    def get(self, id: str | int | None) -> Task:
        if id is None:
            raise ValueError('No id was given')

        entry = self.database.execute(_GET, (id,))
        ...

    def get_list(self) -> List[Task]:
        ...
