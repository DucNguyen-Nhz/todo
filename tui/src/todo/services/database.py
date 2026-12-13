import sqlite3
from typing import List
from sqlite3 import Connection, Cursor

from src.todo.dto.database import Database, DBConnection, DBConfig
from src.todo.exceptions.database import DatabaseConnectionMissing


class SQLite3DBConn(DBConnection[Connection]):
    

    def __init__(self, config: DBConfig):
        self._config = config
        self._instance: Connection | None = None

    @property
    def config(self) -> DBConfig:
        return self._config

        
    @property
    def connection(self) -> Connection | None:
        if self._instance is None:
            self.connect()

        return self._instance
        

    def check(self) -> bool:
        try:

            if self._instance is None:
                raise DatabaseConnectionMissing('No instance initiated')

            self._instance.execute('SELECT 1')
            return True

        except (
            sqlite3.ProgrammingError, 
            sqlite3.OperationalError,
            DatabaseConnectionMissing
        ):
            return False

        
    def connect(self):
        if self.config.db_path is None:
            raise ValueError('No path configured for DB')
        
        if not self.check():
            self._instance = sqlite3.connect(self.config.db_path)

        if self._instance is None:
            self._instance = sqlite3.connect(self.config.db_path)


class SQLite3DB(Database):

    def __init__(self, path: str):
        self._conn: SQLite3DBConn | None = None
        self._config = DBConfig(db_path=path)


    @property
    def connection(self) -> SQLite3DBConn:

        if self._conn is None:

            if self._config is None:
                raise ValueError('No config found for db')

            conn = SQLite3DBConn(self._config)
            conn.connect()
            self._conn = conn       
            return self._conn

        return self._conn
    

    def execute(self, stmt: str, parameters: tuple) -> Cursor:

        if self.connection.connection is None:
            raise DatabaseConnectionMissing('No connection established')
        
        return self.connection.connection.execute(stmt, parameters)


    def executemany(self, stmt: str, parameters: List[tuple]) -> Cursor:
        if self.connection.connection is None:
            raise DatabaseConnectionMissing('No connection established')

        return self.connection.connection.executemany(stmt, parameters)
    
    def commit(self):
        if self.connection.connection is None:
            raise DatabaseConnectionMissing('No connection established')

        self.connection.connection.commit()
