from sqlite3 import Cursor
from typing import List
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class DBConfig:

    host: str | None = None
    port: int | None = None
    username: str | None = None
    password: str | None = None
    db_path: str | None = None # SQLite


class DBPool:
    ...


class DBConnection[T](ABC):

    @property
    @abstractmethod
    def config(self) -> DBConfig:
        ...

    def check(self) -> bool:
        ...

    def connect(self):
        ...
    
    @property
    @abstractmethod
    def connection(self) -> T | None:
        ...
 

class Database(ABC):

    @property
    @abstractmethod
    def connection(self) -> DBConnection:
        ...
    
    def execute(self, stmt: str, parameters: tuple) -> Cursor:
        ...

    def executemany(self, stmt: str, parameters: List[tuple]) -> Cursor:
        ...

    def commit(self):
        ...

# TODO: Implement connection pool
class ConnectionPool(ABC):
    ...


class Repository[T](ABC):
    
    @abstractmethod
    def add(self, entry: T | List[T]):
        ...

    @abstractmethod
    def update(self, entry: T):
        ...

    @abstractmethod
    def delete(self, entry: T):
        ...

    @abstractmethod
    def get(self, id: str | int | None) -> T:
        ...

    @abstractmethod
    def get_list(self) -> List[T]:
        ...
