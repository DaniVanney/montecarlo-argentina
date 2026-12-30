import unittest
from dataclasses import replace
from datetime import date, timedelta

from src.market_data import DailyQuote
from src.quote_quality import HistoryAssessment, QuoteAssessment, QuoteReason, QuoteStatus


class TestHistoryRequirements(unittest.TestCase):
    """Comprueba los mínimos con ruedas ya clasificadas."""

    def setUp(self):
        self.as_of = date(2026, 10, 23)

    def make_history(self, count):
        # Usamos fechas ficticias de lunes a viernes, sin depender de una descarga.
        day = self.as_of
        assessments = []
        while len(assessments) < count:
            if day.weekday() < 5:
                quote = DailyQuote("DEMO-A", day, "ARS", 100, 110, 95, 105, 1500)
                assessments.append(QuoteAssessment(quote, QuoteStatus.VALID))
            day -= timedelta(days=1)

        return HistoryAssessment(tuple(reversed(assessments)), {})

    def test_requires_140_valid_sessions(self):
        self.assertFalse(self.make_history(139).has_minimum_history(self.as_of))
        self.assertTrue(self.make_history(140).has_minimum_history(self.as_of))

    def test_requires_200_sessions_for_initial_split(self):
        history = self.make_history(199)
        self.assertTrue(history.has_minimum_history(self.as_of))
        self.assertFalse(history.has_initial_split_history(self.as_of))
        self.assertTrue(self.make_history(200).has_initial_split_history(self.as_of))

    def test_pending_session_cannot_complete_either_minimum(self):
        for count in (140, 200):
            with self.subTest(count=count):
                items = self.make_history(count).assessments
                pending = QuoteAssessment(
                    replace(items[-1].quote, volume=None),
                    QuoteStatus.PENDING_REVIEW,
                    (QuoteReason.UNKNOWN_VOLUME,),
                )
                history = HistoryAssessment(items[:-1] + (pending,), {})
                self.assertEqual(history.count_valid_sessions(self.as_of), count - 1)
                self.assertEqual(history.has_minimum_history(self.as_of), count == 200)
                self.assertFalse(history.has_initial_split_history(self.as_of))

    def test_leap_day_window_starts_on_march_first(self):
        # El 28 de febrero anterior queda fuera y el 29 actual sí cuenta.
        dates = (date(2023, 2, 28), date(2023, 3, 1), date(2024, 2, 29))
        items = tuple(
            QuoteAssessment(
                DailyQuote("DEMO-A", day, "ARS", 100, 110, 95, 105, 1500),
                QuoteStatus.VALID,
            )
            for day in dates
        )
        history = HistoryAssessment(items, {})
        self.assertEqual(history.count_valid_sessions(dates[-1]), 2)
