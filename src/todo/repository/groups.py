from dataclasses import asdict
from typing import List

from src.todo.dto.database import Database, DBConnection, Repository
from src.todo.dto.task import Group

_INSERT = "INSERT INTO groups (label, description) VALUES (?, ?)"

_COLUMNS = "id, label, description, priority, parent, created_at"

_GET = f"SELECT {_COLUMNS} FROM groups WHERE id = ?"

_LIST = f"SELECT {_COLUMNS} FROM groups ORDER BY created_at"

_UPDATE = "UPDATE groups SET label = ?, description = ?, priority = ?, parent = ? WHERE id = ?"

_DELETE = "DELETE FROM groups WHERE id = ?"

def _to_tuple(entry: Group) -> tuple:
    return (entry.label, entry.description) 

def _from_row(row: tuple) -> Group:
    id, label, description, priority, parent, created_at = row
    return Group(
        id=id,
        label=label,
        description=description,
        parent=parent,
        priority=priority,
        created_at=created_at,
    )



class GroupRepository(Repository[Group]):

    def __init__(self, database: Database):
        self._database = database

    @property
    def database(self) -> Database:
        return self._database


    def add(self, entry: Group | List[Group]):
        try:
            if isinstance(entry, list):
                self.database.executemany(_INSERT, [_to_tuple(item) for item in entry])
            else:
                self.database.execute(_INSERT, _to_tuple(entry))

            self.database.commit()

        except Exception as e:
            raise

    def update(self, entry: Group):
        
        if entry.id is None:
            raise ValueError(f'No id found for task {asdict(entry)}')
            
        self.database.execute(
            _UPDATE,
            (entry.label, entry.description, entry.priority, entry.parent, entry.id)
        )
        self.database.commit()


    def delete(self, entry: Group):
        try:
            if entry.id is None:
                raise ValueError(f'No id found for task: {asdict(entry)}')

            self.database.execute(_DELETE, (entry.id,))
            self.database.commit()
        except Exception as e:
            raise


    def get(self, id: str | int | None) -> Group:
        if id is None:
            raise ValueError('No id was given')

        row = self.database.execute(_GET, (id,)).fetchone()
        if row is None:
            raise LookupError(f'No task found with id: {id}')

        return _from_row(row)

    def get_list(self) -> List[Group]:
        rows = self.database.execute(_LIST, ()).fetchall()
        return [_from_row(row) for row in rows]
