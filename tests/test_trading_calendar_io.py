import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from src.trading_calendar_io import load_trading_calendar


class TestLoadTradingCalendar(unittest.TestCase):
    """Comprueba la lectura del calendario bursátil desde un archivo JSON."""

    def setUp(self):
        self.path = Path(__file__).parent / "fixtures" / "trading_calendar_example.json"

    def load_invalid_calendar(self, data):
        # Usamos un archivo temporal para conservar intacto el ejemplo original.
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid_calendar.json"

            with path.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False)

            return load_trading_calendar(path)

    def test_loads_trading_calendar_from_file(self):
        calendar = load_trading_calendar(self.path)

        self.assertEqual(calendar.start_date, date(2026, 10, 19))
        self.assertEqual(calendar.end_date, date(2026, 10, 24))
        self.assertEqual(calendar.source_reference, "Calendario ficticio para pruebas")

        # Comprobamos que se conserven todas las ruedas y su orden original.
        expected_dates = (
            date(2026, 10, 19),
            date(2026, 10, 20),
            date(2026, 10, 21),
            date(2026, 10, 22),
            date(2026, 10, 23),
        )

        self.assertEqual(calendar.trading_dates, expected_dates)

    def test_rejects_calendar_structures(self):
        #El archivo debe contener un calendario con sus respectivos campos
        with self.assertRaisesRegex(ValueError, "datos del calendario"):
            self.load_invalid_calendar([])

    def test_rejects_invalid_trading_dates_format(self):
        with self.path.open("r", encoding= "utf-8") as file:
            data = json.load(file)

        #Simulamos una fecha escrita con texto en lugar de una lista
        data["trading_dates"] = "2026-10-19"
        with self.assertRaisesRegex(ValueError, "debe contener una lista"):
            self.load_invalid_calendar(data)


    def test_rejects_duplicate_dates_from_file(self):
        with self.path.open("r", encoding= "utf-8") as file:
            data = json.load(file)

        #Repetimos la última rueda para comprobar que se detecte el duplicado
        data["trading_dates"].append(data["trading_dates"][-1])
        with self.assertRaisesRegex(ValueError, "fecha repetida"):
            self.load_invalid_calendar(data)