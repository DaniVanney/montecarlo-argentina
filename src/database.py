import sqlite3
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def connect_database(path: Path):
    """Abre una conexión con la base de datos y la cierrra al terminar"""
    connection = sqlite3.connect(path)
    try:
        #Comprobamos las relaciones entre tablas en cada conexión
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
         #Liberamos la conexión incluso si ocurre un error
         connection.close()