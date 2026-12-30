import unittest
from dataclasses import replace
from datetime import date, timedelta

from src.outliers import (IQRLimits, calculate_iqr_limits, find_extreme_changes,
                          evaluate_historical_changes,)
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

class TestFindExtremeChanges(unittest.TestCase):
    """Comprueba la identificación de movimientos extremos de una acción."""

    def setUp(self):
        # Con estos cuartiles, los límites son -8 % y 8 %.
        self.limits = IQRLimits("DEMO-A", -2.0, 2.0)

        self.changes = (
            PriceChange("DEMO-A", date(2026, 10, 19), date(2026, 10, 20), 12.0),
            PriceChange("DEMO-A", date(2026, 10, 20), date(2026, 10, 21), 3.0),
            PriceChange("DEMO-A", date(2026, 10, 21), date(2026, 10, 22), -10.0),
            PriceChange("DEMO-A", date(2026, 10, 22), date(2026, 10, 23), -1.0),
        )

    def test_finds_extreme_changes(self):
        extreme_changes = find_extreme_changes(self.changes, self.limits)

        # Conservamos las variaciones originales y su orden cronológico.
        expected = (self.changes[0], self.changes[2])

        self.assertEqual(extreme_changes, expected)

    def test_returns_empty_tuple_without_extreme_changes(self):
        changes = (self.changes[1], self.changes[3])

        extreme_changes = find_extreme_changes(changes, self.limits)

        self.assertEqual(extreme_changes, ())

    def test_accepts_changes_at_limits(self):
        # Una variación que coincide con el límite sigue dentro del intervalo.
        changes = (
            replace(self.changes[0], percentage_change=-8.0),
            replace(self.changes[1], percentage_change=8.0),
        )

        extreme_changes = find_extreme_changes(changes, self.limits)

        self.assertEqual(extreme_changes, ())

    def test_accepts_empty_history(self):
        extreme_changes = find_extreme_changes((), self.limits)

        self.assertEqual(extreme_changes, ())

    def test_rejects_limits_from_another_instrument(self):
        other_limits = IQRLimits("DEMO-B", -2.0, 2.0)

        with self.assertRaises(ValueError):
            find_extreme_changes(self.changes, other_limits)

    def test_rejects_non_numeric_changes(self):
        for value in ("12.0", None, True):
            with self.subTest(value=value):
                invalid_change = replace(
                    self.changes[0], percentage_change=value
                )

                with self.assertRaises(TypeError):
                    find_extreme_changes((invalid_change,), self.limits)

    def test_rejects_non_finite_changes(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with self.subTest(value=value):
                invalid_change = replace(
                    self.changes[0], percentage_change=value
                )

                with self.assertRaises(ValueError):
                    find_extreme_changes((invalid_change,), self.limits)

    def test_finds_no_extremes_when_all_changes_are_equal(self):
        # Simulamos varias ruedas consecutivas sin cambios en el cierre.
        changes = tuple(
            replace(change, percentage_change=0.0)
            for change in self.changes
        )

        limits = calculate_iqr_limits(changes)
        extreme_changes = find_extreme_changes(changes, limits)

        self.assertEqual(limits.iqr, 0.0)
        self.assertEqual(extreme_changes, ())

    def test_detects_change_when_iqr_is_zero(self):
        # Usamos las primeras tres ruedas como referencia histórica.
        history = tuple(
            replace(change, percentage_change=0.0)
            for change in self.changes[:3]
        )

        limits = calculate_iqr_limits(history)

        new_change = replace(self.changes[3], percentage_change=2.0)

        extreme_changes = find_extreme_changes((new_change,), limits)

        self.assertEqual(extreme_changes, (new_change,))

    def test_detects_changes_just_outside_limits(self):
        # Evitamos redondear las variaciones antes de compararlas.
        changes = (
            replace(self.changes[0], percentage_change=-8.0001),
            replace(self.changes[1], percentage_change=-7.9999),
            replace(self.changes[2], percentage_change=7.9999),
            replace(self.changes[3], percentage_change=8.0001),
        )

        extreme_changes = find_extreme_changes(changes, self.limits)

        self.assertEqual(extreme_changes, (changes[0], changes[3]))

    def test_wider_limits_reduce_detected_extremes(self):
        # Ampliamos el intervalo utilizando un multiplicador mayor.
        wider_limits = replace(self.limits, multiplier=2.0)

        extreme_changes = find_extreme_changes(self.changes, wider_limits)

        self.assertEqual(extreme_changes, (self.changes[0],))

class TestEvaluateHistoricalChanges(unittest.TestCase):
    """Comprueba la detección de movimientos extremos con información histórica."""

    def setUp(self):
        self.changes = (
            PriceChange("DEMO-A", date(2026, 10, 19), date(2026, 10, 20), 0.0),
            PriceChange("DEMO-A", date(2026, 10, 20), date(2026, 10, 21), 2.0),
            PriceChange("DEMO-A", date(2026, 10, 21), date(2026, 10, 22), 5.0),
        )

    def test_accepts_empty_history(self):
        results = evaluate_historical_changes(())

        self.assertEqual(results, {})

    def test_requires_thirty_previous_changes(self):
        start = date(2026, 1, 1)
        changes = []

        # Generamos fechas ficticias para comprobar el mínimo de observaciones.
        for day in range(31):
            change = PriceChange(
                instrument_id="DEMO-A",
                previous_date=start + timedelta(days=day),
                current_date=start + timedelta(days=day + 1),
                percentage_change=1.0,
            )

            changes.append(change)

        results = evaluate_historical_changes(tuple(changes))

        # Las primeras 30 variaciones todavía no tienen historial suficiente.
        for change in changes[:30]:
            self.assertIsNone(results[change.current_date])

        # La variación número 31 ya puede evaluarse.
        self.assertIs(results[changes[30].current_date], False)

    def test_excludes_current_change_from_limits(self):
        results = evaluate_historical_changes(
            self.changes,
            minimum_changes=2,
        )

        # El 5 % debe compararse únicamente con las variaciones de 0 % y 2 %.
        self.assertIs(results[date(2026, 10, 22)], True)

    def test_future_changes_do_not_affect_previous_results(self):
        original = evaluate_historical_changes(
            self.changes,
            minimum_changes=2,
        )

        # Incorporamos una variación posterior de gran magnitud.
        future_change = PriceChange(
            "DEMO-A",
            date(2026, 10, 22),
            date(2026, 10, 23),
            50.0,
        )

        extended = evaluate_historical_changes(
            self.changes + (future_change,),
            minimum_changes=2,
        )

        # Los resultados anteriores deben permanecer intactos.
        for day, result in original.items():
            self.assertIs(extended[day], result)

    def test_applies_custom_multiplier(self):
        results = evaluate_historical_changes(
            self.changes,
            minimum_changes=2,
            multiplier=4.0,
        )

        # Con este multiplicador, el límite superior aumenta hasta el 5,5 %.
        self.assertIs(results[date(2026, 10, 22)], False)

    def test_excludes_changes_older_than_twelve_months(self):
        changes = (
            PriceChange("DEMO-A", date(2025, 10, 20), date(2025, 10, 21), 1.0),
            PriceChange("DEMO-A", date(2026, 10, 16), date(2026, 10, 19), 1.0),
            PriceChange("DEMO-A", date(2026, 10, 19), date(2026, 10, 20), 1.0),
        )

        results = evaluate_historical_changes(changes, minimum_changes=2)

        # La primera variación comienza justo en el límite permitido.
        self.assertIs(results[date(2026, 10, 20)], False)

        older_change = replace(changes[0], previous_date=date(2025, 10, 17))

        results = evaluate_historical_changes(
            (older_change, changes[1], changes[2]),
            minimum_changes=2,
        )

        # Uno de los cierres queda fuera de los doce meses permitidos.
        self.assertIsNone(results[date(2026, 10, 20)])

    def test_handles_leap_year(self):
        changes = (
            PriceChange("DEMO-A", date(2023, 2, 28), date(2023, 3, 1), 1.0),
            PriceChange("DEMO-A", date(2024, 2, 27), date(2024, 2, 28), 1.0),
            PriceChange("DEMO-A", date(2024, 2, 28), date(2024, 2, 29), 1.0),
        )

        results = evaluate_historical_changes(changes, minimum_changes=2)

        self.assertIs(results[date(2024, 2, 29)], False)

    def test_rejects_mixed_instruments(self):
        other_change = replace(self.changes[1], instrument_id="DEMO-B")

        with self.assertRaises(ValueError):
            evaluate_historical_changes((self.changes[0], other_change))

    def test_rejects_unordered_changes(self):
        changes = (self.changes[1], self.changes[0])

        with self.assertRaises(ValueError):
            evaluate_historical_changes(changes)

    def test_rejects_invalid_parameters(self):
        # Modificamos un parámetro por vez para identificar cada error.
        invalid_parameters = (
            (0, 1.5, ValueError),
            (-1, 1.5, ValueError),
            (True, 1.5, TypeError),
            (2.5, 1.5, TypeError),
            (30, 0, ValueError),
            (30, -1.5, ValueError),
            (30, float("nan"), ValueError),
            (30, float("inf"), ValueError),
            (30, "1.5", TypeError),
        )

        for minimum, multiplier, error in invalid_parameters:
            with self.subTest(minimum=minimum, multiplier=multiplier):
                with self.assertRaises(error):
                    evaluate_historical_changes(
                        self.changes,
                        minimum_changes=minimum,
                        multiplier=multiplier,
                    )