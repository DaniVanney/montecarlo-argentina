import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.database import connect_database
from src.schema import create_catalog_snapshots_table, create_instruments_table
from src.schema import create_downloads_table
from src.schema import create_daily_quotes_table
from src.schema import create_corporate_actions_table
from src.schema import create_quote_assessments_table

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

class DownloadTestCase(unittest.TestCase):
    """Prepara un catálogo y un instrumento para las pruebas de almacenamiento."""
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

class TestDownloadsTable(DownloadTestCase):
    """Comprueba el registro de las descargas de cotizaciones."""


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

class TestDailyQuotesTable(DownloadTestCase):
    """Comprueba el almacenamiento de las cotizaciones diarias"""
    def setUp(self):
        #Reutilizamos el catálogo y el instrumento de las pruebas anterioes
        super().setUp()
        create_daily_quotes_table(self.connection)

        result = self.connection.execute(
            self.insert_download,
            ("2026-10-21T18:00:00-03:00", "success", None),
        )
        self.download_id = result.lastrowid

        self.insert_quote = """
            INSERT INTO daily_quotes(
                download_id, trading_date, currency, open_price, high_price,
                low_price, close_price, volume
            ) VALUES (?,?, 'ARS', ?,?,?,?,?)
            
        """
        

    def test_preserves_daily_quotes(self):
        #Un volumen desconocido debe distinguirse de un volumen igual a cero
        self.connection.executemany(
            self.insert_quote,(
                (self.download_id, "2026-10-19", 100, 110, 95, 105, 0),
                (self.download_id, "2026-10-20", 105, 115, 100, 110, None),
            ),
        )

        result = self.connection.execute(
            "SELECT close_price, volume FROM daily_quotes ORDER BY trading_date"
        ).fetchall()

        self.assertEqual(result, [(105.0, 0), (110.0, None)])

    def test_rejects_invalid_prices(self):
        invalid_prices = (
            (120, 110, 95, 105), #Apertura superior al máximo
            (100, 110, 95, 90), #Cierre inferior al mínimo
            (100, 90, 110, 105), #Mínimo superior al máximo
            (100, 110, 0, 105), #Precio mínimo igual a cero
        )

        for prices in invalid_prices:
            with self.subTest(prices=prices):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.connection.execute(
                        self.insert_quote,
                        (self.download_id, "2026-10-19", *prices, 1000),
                    )

class TestCorporateActionsTable(DownloadTestCase):
    """ Comprueba el almacenamiento de dividendos y desdoblamientos"""

    def setUp(self):
        super().setUp()
        create_corporate_actions_table(self.connection)

        result = self.connection.execute(
            self.insert_download,
            ("2026-10-21T18:00:00-03:00", "success", None)
        )
        self.download_id = result.lastrowid

        self.insert_event = """
            INSERT INTO corporate_actions(
                download_id, event_date, dividend, split_ratio
            ) VALUES(?,?,?,?)
        """

    def test_preserves_corporate_actions(self):
        #Una misma fecha puede tener un dividendo y un desdoblamiento
        self.connection.executemany(
            self.insert_event,
            (
                (self.download_id, "2026-10-15", 93.38, None),
                (self.download_id, "2026-10-19", None, 2.0),
                (self.download_id, "2026-10-20", 15.50, 0.5),
            ),
        )

        result = self.connection.execute(
            "SELECT dividend, split_ratio FROM corporate_actions ORDER BY event_date"
        ).fetchall()

        self.assertEqual(result, [(93.38, None), (None, 2.0), (15.50, 0.5)])

    def test_rejects_invalid_events(self):
        invalid_events =(
            (None, None),
            (0, None),
            (-10, None),
            (None, 0),
            (None, -2),
        )

        for dividend, split_ratio in invalid_events:
            with self.subTest(dividend, split_ratio = split_ratio):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.connection.execute(
                        self.insert_event,
                        (self.download_id, "2026-10-19", dividend, split_ratio),
                    )

class TestQuoteAssessmentsTable(DownloadTestCase):
    """Comprueba el almacenamiento de las evaluaciones de calidad"""

    def setUp(self):
        super().setUp()
        create_daily_quotes_table(self.connection)
        create_quote_assessments_table(self.connection)

        download = self.connection.execute(
            self.insert_download,
            ("2026-10-21T18:00:00-03:00", "success", None),
        )

        #Necesitamos una cotización para registrar sus evaluaciones
        quote = self.connection.execute(
            """
            INSERT INTO daily_quotes(
                download_id, trading_date, currency, open_price, high_price, low_price, close_price, volume
            ) VALUES(?, '2026-10-20', 'ARS', 100, 110, 95, 105, 1000)
            """,
            (download.lastrowid,),
        )
        self.quote_id = quote.lastrowid

        self.insert_assessment = """
            INSERT INTO quote_assessments(
                quote_id, status, iqr_result, as_of, assessed_at
            ) VALUES (?,?,?, '2026-10-21', ?)
        """

    def test_preserves_previous_assessments(self):
        #Conservamos la evaluación inicial aunque después confirmemos el cierre.
        self.connection.executemany(
            self.insert_assessment,
            (
                (self.quote_id, "pending_review", "not_applicable", "2026-10-21T18:05:00-03:00"),
                (self.quote_id, "valid", "insufficient_history", "2026-10-21T18:30:00-03:00"),
            ),
        )
        result = self.connection.execute(
            "SELECT status, iqr_result FROM quote_assessments ORDER BY assessed_at"
        ).fetchall()

        self.assertEqual(result, [
            ("pending_review", "not_applicable"),
            ("valid", "insufficient_history"),
        ])

    def test_rejects_unknown_assessment_values(self):
        invalid_cases = (
            ("unknown", "normal"),
            ("valid", "unknown"),
        )

        for status, iqr_result in invalid_cases:
            with self.subTest(status = status, iqr_result= iqr_result):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.connection.execute(
                        self.insert_assessment,
                        (self.quote_id, status, iqr_result, "2026-10-21T18:05:00-03:00"),
                    )