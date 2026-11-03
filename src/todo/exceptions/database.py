from src.todo.dto.database import DBConfig


class DBConnectionError(Exception):

    def __init__(self, dbconnect: DBConfig):
        
        self.message = ...
        super().__init__(self.message)

