import sqlite3
from sqlite3 import Connection

from src.todo.dto.database import Database, DBConnection, DBConfig
from src.todo.exceptions.database import DBConnectionError

# Singleton class here
# TODO: Implement pooling


class SQLiteDBConnection(DBConnection[Connection]):

    def __init__(self, config: DBConfig):
        self._config = config
        self._connection = None
    
    @property
    def config(self) -> DBConfig:
        return self._config
    
    def check(self) -> bool:
        ...
    
    @property
    def connection(self) -> Connection | None:
        return self._connection
    
    def connect(self):
        if self._config.db_path is None:
            raise ValueError("SQLite: Config does not have DB path")

        self._connection = sqlite3.connect(self._config.db_path)


class SQLiteDB(Database):
    
    def __init__(self, connection: DBConnection):
        self._connection = connection

    @property
    def connection(self) -> DBConnection:
        
        if not self._connection.check():
            raise DBConnectionError(self._connection.config)

        return self._connection


    def execute(self, stmt: str, parameters: tuple):
        
        self.connection
