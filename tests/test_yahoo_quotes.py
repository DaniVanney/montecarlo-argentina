import unittest
from datetime import date
from unittest.mock import patch
from pandas import DataFrame, DatetimeIndex

from src.catalog import Instrument
from src.yahoo_quotes import convert_history, download_history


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