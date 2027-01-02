import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.database import connect_database
from src.schema import create_catalog_snapshots_table, create_instruments_table
from src.schema import create_downloads_table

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

class TestDownloadsTable(unittest.TestCase):
    """Comprueba el registro de las descargas de cotizaciones"""
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        path = Path(directory) / "test.db"
        self.connection = self.enterContext(connect_database(path))

        create_catalog_snapshots_table(self.connection)
        create_instruments_table(self.connection)
        create_downloads_table(self.connection)

        # Necesitamos un catálogo y una acción para registrar sus descargas.
        self.connection.execute(
            """
            INSERT INTO catalog_snapshots(
                snapshot_id, reference_date, source_reference, created_at
            ) VALUES (1, '2026-10-20', 'Listado de prueba', '2026-10-20T18:00:00-03:00')
            """
        )

        self.connection.execute(
            """
            INSERT INTO instruments(
                snapshot_id, instrument_id, company_id, company_name,
                share_class, panel, source_symbol
            ) VALUES (1, 'DEMO-A', 'DEMO', 'Empresa de ejemplo', 'A', 'General', 'DEMO-A.BA')
            """
        )

        self.insert_download = """
            INSERT INTO downloads (
                snapshot_id, instrument_id, source, start_date, end_date, downloaded_at, status, error_message
            ) VALUES (1, 'DEMO-A', 'yfinance', '2026-10-01', '2026-10-21', ?,?,?)
        """

    def test_preserves_download_attempts(self):
        #El segundo intento tiene éxito y conservamos el fallo anterior
        self.connection.executemany(
            self.insert_download,
            (
            ("2026-10-21T18:00:00-03:00", "failed", "Error de conexión"),
            ("2026-10-21T18:05:00-03:00", "success", None),
            ),
        )

        result = self.connection.execute(
            "SELECT status, error_message FROM downloads ORDER BY download_id"
        ).fetchall()

        self.assertEqual(result, [("failed", "Error de conexión"), ("success", None)])

    def test_rejects_inconsistent_download_status(self):
        invalid_cases = (
            ("success", "Error de conexión"),
            ("failed", None),
            ("failed", ""),
            ("failed", " "),
            ("unknown", None),
        )

        for status, message in invalid_cases:
            with self.subTest(status= status, message = message):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.connection.execute(
                        self.insert_download, ("2026-10-21T18:00:00-03:00", status, message),
                    )