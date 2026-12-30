import unittest
from dataclasses import replace
from datetime import date

from src.market_data import DailyQuote
from src.quality_summary import summarize_quality
from src.quote_quality import QuoteReason, QuoteStatus, assess_history
from src.trading_calendar import TradingCalendar


class TestQualitySummary(unittest.TestCase):
    def setUp(self):
        self.days = tuple(date(2026, 10, day) for day in range(19, 24))
        self.calendar = TradingCalendar(
            date(2025, 10, 24), date(2026, 10, 24), "Ejemplo", self.days
        )
        self.quote = DailyQuote("DEMO-A", self.days[0], "ARS", 100, 110, 90, 105, 500)

    def summarize(self, quotes):
        history = assess_history(
            quotes, self.calendar, confirmed_dates=set(self.days), as_of=self.days[-1]
        )
        return summarize_quality(history, self.calendar, "DEMO-A", self.days[-1])

    def test_keeps_instrument_without_quotes(self):
        summary = self.summarize(())
        self.assertEqual(summary.instrument_id, "DEMO-A")
        self.assertEqual(summary.missing_dates, self.days)
        self.assertEqual(summary.valid_sessions, 0)
        self.assertFalse(summary.has_minimum_history)
        self.assertFalse(summary.has_initial_split_history)

    def test_distinguishes_pending_quotes_from_missing_dates(self):
        second = replace(self.quote, trading_date=self.days[1], volume=0)
        summary = self.summarize((self.quote, second))
        self.assertEqual(summary.expected_sessions, 5)
        self.assertEqual(summary.missing_dates, self.days[2:])
        self.assertEqual(summary.statuses[QuoteStatus.PENDING_REVIEW], 1)
        self.assertEqual(summary.valid_sessions, 1)
        self.assertEqual(summary.reasons[QuoteReason.ZERO_VOLUME], 1)
        self.assertEqual(summary.reasons[QuoteReason.REPEATED_CLOSE], 1)

    def test_separates_pending_and_evaluated_changes(self):
        prices = (100, 100, 102, 108, 109)
        quotes = tuple(
            replace(self.quote, trading_date=day, close_price=price)
            for day, price in zip(self.days, prices, strict=True)
        )
        history = assess_history(
            quotes, self.calendar, confirmed_dates=set(self.days),
            as_of=self.days[-1], minimum_changes=2,
        )
        result = summarize_quality(history, self.calendar, "DEMO-A", self.days[-1])
        self.assertEqual(result.iqr_pending, 2)
        self.assertEqual(result.iqr_evaluated, 2)
        self.assertEqual(result.extreme_changes, 1)
        self.assertEqual(result.valid_sessions, 5)
        self.assertIn("Estimación no disponible", result.history_message)

    def test_missing_session_breaks_the_daily_change(self):
        quotes = tuple(
            replace(self.quote, trading_date=self.days[i]) for i in (0, 1, 3, 4)
        )
        summary = self.summarize(quotes)
        # Solo se pueden comparar lunes con martes y jueves con viernes.
        self.assertEqual(summary.iqr_pending, 2)
        self.assertEqual(summary.iqr_evaluated, 0)
        self.assertEqual(summary.missing_dates, (self.days[2],))
