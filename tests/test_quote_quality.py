import unittest
from dataclasses import replace
from datetime import date

from src.market_data import DailyQuote
from src.quote_quality import QuoteStatus, QuoteReason, QuoteAssessment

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

class TestQuoteAssessment(unittest.TestCase):
    """Comprueba que se conserve la cotización y los motivos de su clasificación."""

    def setUp(self):
        self.quote = DailyQuote(
            instrument_id="DEMO-A",
            trading_date=date(2026, 10, 20),
            currency="ARS",
            open_price=100.0,
            high_price=110.0,
            low_price=95.0,
            close_price=105.0,
            volume=1500,
        )

    def test_accepts_valid_quote_without_reasons(self):
        assessment = QuoteAssessment(self.quote, QuoteStatus.VALID)

        self.assertEqual(assessment.quote, self.quote)
        self.assertEqual(assessment.status, QuoteStatus.VALID)
        self.assertEqual(assessment.reasons, ())

    def test_accepts_quote_with_notes(self):
        assessment = QuoteAssessment(
            quote=self.quote,
            status=QuoteStatus.VALID_WITH_NOTES,
            reasons=(QuoteReason.REPEATED_CLOSE,),
        )

        self.assertEqual(assessment.reasons, (QuoteReason.REPEATED_CLOSE,))

    def test_preserves_multiple_reasons(self):
        # Simulamos una rueda sin variación de precios y con volumen cero.
        quote = replace(
            self.quote,
            open_price=105.0,
            high_price=105.0,
            low_price=105.0,
            volume=0,
        )

        reasons = (
            QuoteReason.ZERO_VOLUME,
            QuoteReason.FLAT_PRICES,
        )

        assessment = QuoteAssessment(
            quote=quote,
            status=QuoteStatus.PENDING_REVIEW,
            reasons=reasons,
        )

        self.assertEqual(assessment.quote, quote)
        self.assertEqual(assessment.reasons, reasons)
        self.assertFalse(assessment.status.counts_toward_minimum)

    def test_rejects_invalid_quote_type(self):
        with self.assertRaises(TypeError):
            QuoteAssessment(None, QuoteStatus.VALID)

    def test_rejects_invalid_status_type(self):
        with self.assertRaises(TypeError):
            QuoteAssessment(self.quote, "valid")

    def test_rejects_invalid_reasons_container(self):
        with self.assertRaises(TypeError):
            QuoteAssessment(
                quote=self.quote,
                status=QuoteStatus.VALID_WITH_NOTES,
                reasons=[QuoteReason.REPEATED_CLOSE],
            )

    def test_rejects_invalid_reason_type(self):
        with self.assertRaises(TypeError):
            QuoteAssessment(
                quote=self.quote,
                status=QuoteStatus.VALID_WITH_NOTES,
                reasons=("repeated_close",),
            )

    def test_rejects_duplicate_reasons(self):
        reasons = (
            QuoteReason.REPEATED_CLOSE,
            QuoteReason.REPEATED_CLOSE,
        )

        with self.assertRaises(ValueError):
            QuoteAssessment(
                self.quote,
                QuoteStatus.VALID_WITH_NOTES,
                reasons,
            )

    def test_rejects_reasons_for_valid_quote(self):
        with self.assertRaises(ValueError):
            QuoteAssessment(
                self.quote,
                QuoteStatus.VALID,
                (QuoteReason.REPEATED_CLOSE,),
            )

    def test_rejects_missing_reasons(self):
        # Estos estados requieren una explicación.
        statuses = (
            QuoteStatus.VALID_WITH_NOTES,
            QuoteStatus.PENDING_REVIEW,
            QuoteStatus.INVALID,
        )

        for status in statuses:
            with self.subTest(status=status):
                with self.assertRaises(ValueError):
                    QuoteAssessment(self.quote, status)