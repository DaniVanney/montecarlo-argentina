import unittest
from datetime import date
from unittest.mock import patch
from pandas import DataFrame, DatetimeIndex

from src.catalog import Instrument
from src.corporate_actions import CorporateAction
from src.yahoo_quotes import (convert_history, download_history, extract_corporate_actions,)


class TestConvertHistory(unittest.TestCase):
    def test_preserves_close_and_distinguishes_zero_from_missing_volume(self):
        instrument = Instrument(
            instrument_id="DEMO-A",
            company_id="DEMO",
            company_name="Empresa de ejemplo",
            share_class="A",
            panel="General",
            source_symbol="DEMO-A.BA",
        )

        dates = DatetimeIndex(
            ["2026-10-19", "2026-10-20"],
            tz="America/Argentina/Buenos_Aires",
        )
        history = DataFrame(
            {
                "Open": [100.0, 104.0],
                "High": [110.0, 112.0],
                "Low": [95.0, 101.0],
                "Close": [104.0, 108.0],
                # Usamos cierres ajustados distintos para detectar una columna equivocada.
                "Adj Close": [102.0, 106.0],
                "Volume": [0, None],
            },
            index=dates,
        )

        first, second = convert_history(history, instrument, currency="ARS")

        self.assertEqual(first.instrument_id, "DEMO-A")
        self.assertEqual(first.trading_date, date(2026, 10, 19))
        self.assertEqual(first.close_price, 104.0)
        self.assertEqual(first.volume, 0)

        self.assertEqual(second.trading_date, date(2026, 10, 20))
        self.assertEqual(second.close_price, 108.0)
        self.assertIsNone(second.volume)


    def test_rejects_out_of_order_history(self):
        instrument = Instrument(
            instrument_id = "DEMO-A",
            company_id = "DEMO",
            company_name = "Empresa de ejemplo",
            share_class = "A",
            panel="General",
            source_symbol = "DEMO-A.BA",
        )

        # Colocamos la cotización más reciente en la primera fila.
        dates = DatetimeIndex(
            ["2026-10-20", "2026-10-19"],
            tz="America/Argentina/Buenos_Aires",
        )

        history = DataFrame(
            {
                "Open": [100.0, 104.0],
                "High": [110.0, 112.0],
                "Low": [95.0, 101.0],
                "Close": [104.0, 108.0],
                "Volume": [1000, 1200],
            },
            index = dates,
        )

        with self.assertRaisesRegex(ValueError, "fuera de orden"):
            convert_history(history, instrument, currency="ARS")

class TestDownloadHistory(unittest.TestCase):
    def setUp(self):
        self.instrument = Instrument(
            instrument_id = "DEMO-A",
            company_id = "DEMO",
            company_name= "Empresa de ejemplo",
            share_class = "A",
            panel = "General",
            source_symbol = "DEMO-A.BA",
        )

        self.start = date(2026, 10, 19)
        self.end = date(2026, 10, 24)

    def test_returns_history_and_metadata(self):
        expect_history = DataFrame({"Close": [100.0]})
        expect_metadata = {"symbol": "DEMO-A.BA", "currency": "ARS"}

        with patch("src.yahoo_quotes.yf.Ticker") as ticker:
            stock = ticker.return_value
            stock.history.return_value = expect_history
            stock.get_history_metadata.return_value  = expect_metadata

            history, metadata = download_history(self.instrument, self.start, self.end)

        self.assertIs(history, expect_history)
        self.assertIs(metadata, expect_metadata)

        # Comprobamos que la descarga solicite cotizaciones diarias.
        self.assertEqual(stock.history.call_args.kwargs["interval"], "1d")

    def test_rejects_wrong_symbol_or_currency(self):
        invalid_metadata = (
            {"symbol": "OTHER.BA", "currency": "ARS"},
            {"symbol": "DEMO-A.BA", "currency": "USD"},
            {"symbol": "DEMO-A.BA"},
        )

        for metadata in invalid_metadata:
            with self.subTest(metadata=metadata):
                with patch("src.yahoo_quotes.yf.Ticker") as ticker:
                    stock = ticker.return_value
                    stock.history.return_value = DataFrame({"Close": [100.0]})
                    stock.get_history_metadata.return_value = metadata

                    with self.assertRaises(ValueError):
                        download_history(self.instrument, self.start, self.end)

    def test_rejects_empty_history(self):
        with patch("src.yahoo_quotes.yf.Ticker") as ticker:
            stock = ticker.return_value
            stock.history.return_value = DataFrame()

            with self.assertRaisesRegex(ValueError, "no devolvió cotizaciones"):
                download_history(self.instrument, self.start, self.end)
class TestExtractCorporateActions(unittest.TestCase):
    """Comprueba la extracción de dividendos y desdoblamientos."""

    def setUp(self):
        self.instrument = Instrument(
            instrument_id="DEMO-A",
            company_id="DEMO",
            company_name="Empresa de ejemplo",
            share_class="A",
            panel="General",
            source_symbol="DEMO-A.BA",
        )

        self.dates = DatetimeIndex(
            ["2026-05-04", "2026-05-05", "2026-05-06", "2026-05-07"],
            tz="America/Argentina/Buenos_Aires",
        )

    def test_extracts_reported_events(self):
        # Incluimos un día sin eventos y otro con ambos eventos.
        history = DataFrame(
            {
                "Dividends": [0.0, 93.38, 0.0, 15.0],
                "Stock Splits": [0.0, 0.0, 2.0, 3.0],
            },
            index=self.dates,
        )

        events = extract_corporate_actions(history, self.instrument)

        expected_events = (
            CorporateAction("DEMO-A", date(2026, 5, 5), dividend=93.38),
            CorporateAction("DEMO-A", date(2026, 5, 6), split_ratio=2.0),
            CorporateAction("DEMO-A", date(2026, 5, 7), dividend=15.0, split_ratio=3.0),
        )

        self.assertEqual(events, expected_events)


    def test_rejects_missing_event_data(self):
        #Comprobamos qué ocurre cuando falta alguno de los dos datos.
        for dividend, split_ratio in ( (None, 0.0), (0.0, None), (None, None),):
            with self.subTest(dividend = dividend, split_ratio = split_ratio):
                history = DataFrame({"Dividends": [dividend], "Stock Splits": [split_ratio], }, index= self.dates[:1],)

                with self.assertRaisesRegex(ValueError, "Faltan datos"):
                    extract_corporate_actions(history, self.instrument)