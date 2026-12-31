import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.database import connect_database

class TestDatabaseConnection(unittest.TestCase):
    """Comprueba el funcionamiento de la conexión con SQLite"""
    def test_creates_and_closes_databases(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"

            with connect_database(path) as connection:
                result = connection.execute ("SELECT 1").fetchone()
                self.assertEqual(result, (1,))
                self.assertTrue(path.exists())

            #Una vez cerrada la conexión, no podemos realizar consultas
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute("SELECT 1")

    def test_enables_foreign_keys(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            with connect_database(path) as connection:
                result = connection.execute("PRAGMA foreign_keys").fetchone()

                #SQLite deculeve 1 cuando las claves foráneas están activadas
                self.assertEqual(result, (1,))