import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.database import connect_database
from src.schema import create_catalog_snapshots_table, create_instruments_table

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


class TestInstrumentsTable(unittest.TestCase):
    """Comprueba la relación entre los instrumentos y el catálogo"""
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        path = Path(self.directory.name) / "test.db"
        self.connection = self.enterContext(connect_database(path))

        create_catalog_snapshots_table(self.connection)
        create_instruments_table(self.connection)

        #Usamos la misma consulta para registrar instrumentos en ambas pruebas
        self.insert_instrument ="""
                                INSERT INTO instruments (
                                    snapshot_id, instrument_id, company_id, company_name, share_class, panel, source_symbol
                                ) VALUES (?, 'DEMO-A', 'DEMO', 'Empresa de ejemplo', 'A', 'General', NULL)

                                """

    def test_accepts_instruments_in_different_catalogs(self):
        #Creamos dos versiones del catálogo en fechas distintas
        self.connection.executemany(
            """
            INSERT INTO catalog_snapshots(
                snapshot_id, reference_date, source_reference, created_at
            ) VALUES(?,?,?,?)
            """,
            (
                (1, "2026-10-20", "Listado de prueba", "2026-10-20T18:00:00-03:00"),
                (2, "2026-10-21", "Listado de prueba", "2026-10-21T18:00:00-03:00"),
            ),
        )

        self.connection.execute(self.insert_instrument, (1,))
        self.connection.execute(self.insert_instrument, (2,))
        result = self.connection.execute(
            "SELECT snapshot_id FROM instruments ORDER BY snapshot_id"
        ).fetchall()

        self.assertEqual(result, [(1,), (2,)])

        #La misma acción no puede repetirse dentro de una versión
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(self.insert_instrument, (1,))

    def test_rejects_instruments_without_catalog(self):
        #Todavía no existe ninguna versión del catálogo
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(self.insert_instrument, (1,))