import unittest
from datetime import date, timedelta

from src.market_data import DailyQuote
from src.quote_quality import HistoryAssessment, QuoteAssessment, QuoteStatus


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
