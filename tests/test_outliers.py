import unittest
from dataclasses import replace
from datetime import date

from src.outliers import IQRLimits, calculate_iqr_limits
from src.market_data import PriceChange


class TestIQRLimits(unittest.TestCase):
    """Comprueba el cálculo y la validación de los límites estadísticos."""

    def test_calculates_limits(self):
        limits = IQRLimits("DEMO-A", -2.0, 1.0)

        # La distancia entre ambos cuartiles es de 3 puntos porcentuales.
        self.assertEqual(limits.iqr, 3.0)
        self.assertEqual(limits.lower_limit, -6.5)
        self.assertEqual(limits.upper_limit, 5.5)

    def test_accepts_custom_multiplier(self):
        limits = IQRLimits("DEMO-A", -2.0, 1.0, multiplier=2.0)

        # Un multiplicador mayor amplía los límites.
        self.assertEqual(limits.lower_limit, -8.0)
        self.assertEqual(limits.upper_limit, 7.0)

    def test_accepts_equal_quartiles(self):
        # Los cuartiles pueden coincidir si muchas variaciones son iguales.
        limits = IQRLimits("DEMO-A", 1.0, 1.0)

        self.assertEqual(limits.iqr, 0.0)
        self.assertEqual(limits.lower_limit, 1.0)
        self.assertEqual(limits.upper_limit, 1.0)

    def test_rejects_blank_identifier(self):
        for identifier in ("", "   "):
            with self.subTest(identifier=identifier):
                with self.assertRaises(ValueError):
                    IQRLimits(identifier, -2.0, 1.0)

    def test_rejects_non_text_identifier(self):
        with self.assertRaises(TypeError):
            IQRLimits(123, -2.0, 1.0)

    def test_rejects_non_numeric_values(self):
        invalid_values = (
            ("-2", 1.0, 1.5),
            (-2.0, None, 1.5),
            (-2.0, 1.0, True),
        )

        for q1, q3, multiplier in invalid_values:
            with self.subTest(q1=q1, q3=q3, multiplier=multiplier):
                with self.assertRaises(TypeError):
                    IQRLimits("DEMO-A", q1, q3, multiplier)

    def test_rejects_non_finite_values(self):
        invalid_values = (
            (float("-inf"), 1.0, 1.5),
            (-2.0, float("inf"), 1.5),
            (-2.0, 1.0, float("nan")),
        )

        for q1, q3, multiplier in invalid_values:
            with self.subTest(q1=q1, q3=q3, multiplier=multiplier):
                with self.assertRaises(ValueError):
                    IQRLimits("DEMO-A", q1, q3, multiplier)

    def test_rejects_inverted_quartiles(self):
        with self.assertRaises(ValueError):
            IQRLimits("DEMO-A", 3.0, 1.0)

    def test_rejects_non_positive_multiplier(self):
        for multiplier in (0, -1.5):
            with self.subTest(multiplier=multiplier):
                with self.assertRaises(ValueError):
                    IQRLimits("DEMO-A", -2.0, 1.0, multiplier)

class TestCalculateIQRLimits(unittest.TestCase):
    """Comprueba el cálculo de los cuartiles a partir de variaciones históricas."""

    def setUp(self):
        # Las variaciones están ordenadas por fecha, como en un historial real.
        self.changes = (
            PriceChange("DEMO-A", date(2026, 10, 19), date(2026, 10, 20), 2.0),
            PriceChange("DEMO-A", date(2026, 10, 20), date(2026, 10, 21), -4.0),
            PriceChange("DEMO-A", date(2026, 10, 21), date(2026, 10, 22), 6.0),
            PriceChange("DEMO-A", date(2026, 10, 22), date(2026, 10, 23), -2.0),
        )

    def test_calculates_quartiles_and_limits(self):
        limits = calculate_iqr_limits(self.changes)

        self.assertEqual(limits.instrument_id, "DEMO-A")
        self.assertEqual(limits.q1, -2.5)
        self.assertEqual(limits.q3, 3.0)
        self.assertEqual(limits.iqr, 5.5)
        self.assertEqual(limits.lower_limit, -10.75)
        self.assertEqual(limits.upper_limit, 11.25)

    def test_applies_custom_multiplier(self):
        limits = calculate_iqr_limits(self.changes, multiplier=2.0)

        self.assertEqual(limits.lower_limit, -13.5)
        self.assertEqual(limits.upper_limit, 14.0)

    def test_rejects_empty_history(self):
        with self.assertRaises(ValueError):
            calculate_iqr_limits(())

    def test_rejects_mixed_instruments(self):
        # La segunda variación pertenece a otra acción.
        other_change = replace(self.changes[1], instrument_id="DEMO-B")

        changes = (self.changes[0], other_change)

        with self.assertRaises(ValueError):
            calculate_iqr_limits(changes)

    def test_rejects_non_numeric_changes(self):
        for value in ("2.5", None, True):
            with self.subTest(value=value):
                invalid_change = replace(
                    self.changes[1], percentage_change=value
                )

                with self.assertRaises(TypeError):
                    calculate_iqr_limits((self.changes[0], invalid_change))

    def test_rejects_non_finite_changes(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with self.subTest(value=value):
                invalid_change = replace(
                    self.changes[1], percentage_change=value
                )

                with self.assertRaises(ValueError):
                    calculate_iqr_limits((self.changes[0], invalid_change))