import unittest

from src.quote_quality import QuoteStatus


class TestQuoteStatus(unittest.TestCase):
    """Comprueba qué cotizaciones cuentan para alcanzar el historial mínimo."""

    def test_valid_quote_counts_toward_minimum(self):
        status = QuoteStatus.VALID

        self.assertTrue(status.counts_toward_minimum)

    def test_valid_quote_with_notes_counts_toward_minimum(self):
        # Una cotización puede tener observaciones y seguir siendo válida.
        status = QuoteStatus.VALID_WITH_NOTES

        self.assertTrue(status.counts_toward_minimum)

    def test_pending_quote_does_not_count_toward_minimum(self):
        # Hasta completar la revisión, la cotización queda fuera del conteo.
        status = QuoteStatus.PENDING_REVIEW

        self.assertFalse(status.counts_toward_minimum)

    def test_invalid_quote_does_not_count_toward_minimum(self):
        status = QuoteStatus.INVALID

        self.assertFalse(status.counts_toward_minimum)

    def test_rejects_unknown_status(self):
        with self.assertRaises(ValueError):
            QuoteStatus("unknown")