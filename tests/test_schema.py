import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.database import connect_database
from src.schema import create_catalog_snapshots_table

class TestCatalogSnapshotsTable(unittest.TestCase):
    """Comprueba la creación de la tabla de versiones del catálogo."""

    def test_preserves_existing_catalog(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"

            with connect_database(path) as connection:
                create_catalog_snapshots_table(connection)
                connection.execute(
                    """
                    INSERT INTO catalog_snapshots (reference_date, source_reference, created_at) VALUES
                    (?,?,?)
                    """,
                    ("2026-10-23", "Listado de prueba", "2026-10-26T09:30:00-03:00"),
                )

                # Volvemos a crear la tabla para comprobar que conserva los datos.
                create_catalog_snapshots_table(connection)

                result = connection.execute(
                    "SELECT source_reference FROM catalog_snapshots"
                ).fetchall()

                self.assertEqual(result, [("Listado de prueba",)])

    def test_rejects_blank_source_reference(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            with connect_database(path) as connection:
                create_catalog_snapshots_table(connection)

                for reference in ("", " "):
                    with self.subTest(reference):
                        with self.assertRaises(sqlite3.IntegrityError):
                            connection.execute(
                                """
                                INSERT INTO catalog_snapshots (reference_date, source_reference, created_at)
                                VALUES (?,?,?)
                                """,
                                ("2026-10-23", reference, "2026-10-26T09:30:00-03:00"),
                            )