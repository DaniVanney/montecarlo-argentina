import unittest
from dataclasses import replace
from datetime import date

from src.market_data import DailyQuote
from src.trading_calendar import TradingCalendar
from src.quote_quality import(QuoteStatus,
                              QuoteReason,
                              QuoteAssessment,
                              HistoryAssessment,
                              assess_quote,
                              assess_history,
                              )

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

class TestAssessQuote(unittest.TestCase):
    """Comprueba la clasificación automática de una cotización diaria."""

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

        # El calendario incluye el fin de semana, pero sin ruedas previstas.
        self.calendar = TradingCalendar(
            start_date=date(2026, 10, 19),
            end_date=date(2026, 10, 26),
            source_reference="Calendario ficticio para pruebas",
            trading_dates=(
                date(2026, 10, 19),
                date(2026, 10, 20),
                date(2026, 10, 21),
                date(2026, 10, 22),
                date(2026, 10, 23),
            ),
        )

    def assess(
        self,
        quote,
        *,
        close_confirmed=True,
        repeated_close=False,
        extreme_change=False,
    ):
        """Parte de una rueda normal y permite modificar cada condición."""

        return assess_quote(
            quote,
            self.calendar,
            close_confirmed=close_confirmed,
            repeated_close=repeated_close,
            extreme_change=extreme_change,
        )

    def test_accepts_normal_quote(self):
        assessment = self.assess(self.quote)

        self.assertEqual(assessment.status, QuoteStatus.VALID)
        self.assertEqual(assessment.reasons, ())
        self.assertTrue(assessment.status.counts_toward_minimum)

    def test_identifies_repeated_close(self):
        assessment = self.assess(self.quote, repeated_close=True)

        self.assertEqual(assessment.status, QuoteStatus.VALID_WITH_NOTES)
        self.assertEqual(assessment.reasons, (QuoteReason.REPEATED_CLOSE,))

    def test_identifies_extreme_change(self):
        assessment = self.assess(self.quote, extreme_change=True)

        self.assertEqual(assessment.status, QuoteStatus.VALID_WITH_NOTES)
        self.assertEqual(assessment.reasons, (QuoteReason.EXTREME_CHANGE,))

    def test_identifies_flat_prices(self):
        # Hubo operaciones, aunque el precio se mantuvo durante toda la rueda.
        quote = replace(
            self.quote,
            open_price=105.0,
            high_price=105.0,
            low_price=105.0,
        )

        assessment = self.assess(quote)

        self.assertEqual(assessment.status, QuoteStatus.VALID_WITH_NOTES)
        self.assertEqual(assessment.reasons, (QuoteReason.FLAT_PRICES,))

    def test_flags_zero_volume(self):
        quote = replace(self.quote, volume=0)

        assessment = self.assess(quote)

        self.assertEqual(assessment.status, QuoteStatus.PENDING_REVIEW)
        self.assertEqual(assessment.reasons, (QuoteReason.ZERO_VOLUME,))

    def test_flags_unknown_volume(self):
        quote = replace(self.quote, volume=None)

        assessment = self.assess(quote)

        self.assertEqual(assessment.status, QuoteStatus.PENDING_REVIEW)
        self.assertEqual(assessment.reasons, (QuoteReason.UNKNOWN_VOLUME,))

    def test_flags_unconfirmed_close(self):
        assessment = self.assess(self.quote, close_confirmed=False)

        self.assertEqual(assessment.status, QuoteStatus.PENDING_REVIEW)
        self.assertEqual(assessment.reasons, (QuoteReason.UNCONFIRMED_CLOSE,))

    def test_rejects_non_trading_day(self):
        # El sábado está dentro del período, pero no tiene negociación prevista.
        quote = replace(self.quote, trading_date=date(2026, 10, 24))

        assessment = self.assess(quote)

        self.assertEqual(assessment.status, QuoteStatus.INVALID)
        self.assertEqual(assessment.reasons, (QuoteReason.OUTSIDE_CALENDAR,))

    def test_rejects_dates_outside_calendar_period(self):
        # La fecha final del calendario marca el comienzo del siguiente período.
        dates = (
            date(2026, 10, 18),
            date(2026, 10, 26),
        )

        for day in dates:
            with self.subTest(day=day):
                quote = replace(self.quote, trading_date=day)

                with self.assertRaises(ValueError):
                    self.assess(quote)

    def test_rejects_invalid_quote_type(self):
        with self.assertRaises(TypeError):
            self.assess(None)

    def test_rejects_invalid_calendar_type(self):
        with self.assertRaises(TypeError):
            assess_quote(
                self.quote,
                None,
                close_confirmed=True,
                repeated_close=False,
                extreme_change=False,
            )

    def test_rejects_invalid_indicators(self):
        # Modificamos un solo indicador en cada caso.
        invalid_indicators = (
            ("yes", False, False),
            (True, 1, False),
            (True, False, None),
        )

        for confirmed, repeated, extreme in invalid_indicators:
            with self.subTest(
                confirmed=confirmed,
                repeated=repeated,
                extreme=extreme,
            ):
                with self.assertRaises(TypeError):
                    self.assess(
                        self.quote,
                        close_confirmed=confirmed,
                        repeated_close=repeated,
                        extreme_change=extreme,
                    )

    def test_zero_volume_takes_priority_over_repeated_close(self):
        quote = replace(self.quote, volume=0)

        assessment = self.assess(quote, repeated_close=True)

        # Aunque el cierre se repita, debemos revisar el volumen informado.
        self.assertEqual(assessment.status, QuoteStatus.PENDING_REVIEW)
        self.assertIn(QuoteReason.ZERO_VOLUME, assessment.reasons)
        self.assertIn(QuoteReason.REPEATED_CLOSE, assessment.reasons)
        self.assertFalse(assessment.status.counts_toward_minimum)

    def test_non_trading_day_takes_priority_over_unconfirmed_close(self):
        # La cotización corresponde a un sábado sin negociación prevista.
        quote = replace(self.quote, trading_date=date(2026, 10, 24))

        assessment = self.assess(quote, close_confirmed=False)

        self.assertEqual(assessment.status, QuoteStatus.INVALID)
        self.assertIn(QuoteReason.OUTSIDE_CALENDAR, assessment.reasons)
        self.assertIn(QuoteReason.UNCONFIRMED_CLOSE, assessment.reasons)
        self.assertFalse(assessment.status.counts_toward_minimum)             

class TestAssessHistory(unittest.TestCase):
    """Comprueba la clasificación de un historial de cotizaciones."""

    def setUp(self):
        self.dates = tuple(date(2026, 10, day) for day in range(19, 24))

        self.calendar = TradingCalendar(
            start_date=date(2026, 10, 19),
            end_date=date(2026, 10, 26),
            source_reference="Calendario ficticio para pruebas",
            trading_dates=self.dates,
        )

        self.quote = DailyQuote(
            instrument_id="DEMO-A",
            trading_date=self.dates[0],
            currency="ARS",
            open_price=100.0,
            high_price=110.0,
            low_price=95.0,
            close_price=105.0,
            volume=1500,
        )

    def test_accepts_empty_history(self):
        result = assess_history(
            (),
            self.calendar,
            confirmed_dates=set(),
            as_of=self.dates[-1],
        )

        self.assertEqual(result.assessments, ())
        self.assertEqual(result.iqr_results, {})

    def test_identifies_repeated_close_in_history(self):
        # La segunda rueda mantiene el cierre de la primera.
        second_quote = replace(self.quote, trading_date=self.dates[1])

        result = assess_history(
            (self.quote, second_quote),
            self.calendar,
            confirmed_dates=set(self.dates[:2]),
            as_of=self.dates[1],
        )

        self.assertIsInstance(result, HistoryAssessment)
        self.assertEqual(len(result.assessments), 2)

        first, second = result.assessments

        self.assertEqual(first.status, QuoteStatus.VALID)
        self.assertEqual(second.status, QuoteStatus.VALID_WITH_NOTES)
        self.assertEqual(second.reasons, (QuoteReason.REPEATED_CLOSE,))

        # Una sola variación todavía no alcanza para calcular el IQR.
        self.assertEqual(result.iqr_results, {self.dates[1]: None})

    def test_detects_extreme_change_in_history(self):
        prices = (100.0, 100.0, 102.0, 108.0, 109.0)

        quotes = tuple(
            replace(self.quote, trading_date=day, close_price=price)
            for day, price in zip(self.dates, prices, strict=True)
        )

        # Reducimos el mínimo para poder evaluar este historial de cinco ruedas.
        result = assess_history(
            quotes,
            self.calendar,
            confirmed_dates=set(self.dates),
            as_of=self.dates[-1],
            minimum_changes=2,
        )

        thursday = result.assessments[3]

        self.assertEqual(thursday.status, QuoteStatus.VALID_WITH_NOTES)
        self.assertEqual(thursday.reasons, (QuoteReason.EXTREME_CHANGE,))
        self.assertIs(result.iqr_results[self.dates[3]], True)
        self.assertIs(result.iqr_results[self.dates[4]], False)

    def test_excludes_quotes_with_unusable_volume(self):
        for volume in (0, None):
            with self.subTest(volume=volume):
                quotes = [
                    replace(self.quote, trading_date=day)
                    for day in self.dates
                ]

                # Modificamos únicamente el volumen del miércoles.
                quotes[2] = replace(quotes[2], volume=volume)

                result = assess_history(
                    tuple(quotes),
                    self.calendar,
                    confirmed_dates=set(self.dates),
                    as_of=self.dates[-1],
                )

                wednesday = result.assessments[2]

                self.assertEqual(wednesday.status, QuoteStatus.PENDING_REVIEW)

                # El jueves tampoco dispone de un cierre anterior utilizable.
                self.assertNotIn(self.dates[2], result.iqr_results)
                self.assertNotIn(self.dates[3], result.iqr_results)
                self.assertIn(self.dates[4], result.iqr_results)

    def test_excludes_unconfirmed_close(self):
        quotes = tuple(
            replace(self.quote, trading_date=day, close_price=100.0 + index)
            for index, day in enumerate(self.dates)
        )

        # El cierre del miércoles todavía no fue confirmado.
        confirmed_dates = set(self.dates)
        confirmed_dates.remove(self.dates[2])

        result = assess_history(
            quotes,
            self.calendar,
            confirmed_dates=confirmed_dates,
            as_of=self.dates[-1],
        )

        wednesday = result.assessments[2]

        self.assertEqual(wednesday.status, QuoteStatus.PENDING_REVIEW)
        self.assertEqual(wednesday.reasons, (QuoteReason.UNCONFIRMED_CLOSE,))

        self.assertNotIn(self.dates[2], result.iqr_results)
        self.assertNotIn(self.dates[3], result.iqr_results)

    def test_excludes_changes_across_missing_dates(self):
        # Simulamos una descarga en la que falta el miércoles.
        available_dates = self.dates[:2] + self.dates[3:]

        quotes = tuple(
            replace(self.quote, trading_date=day)
            for day in available_dates
        )

        result = assess_history(
            quotes,
            self.calendar,
            confirmed_dates=set(available_dates),
            as_of=self.dates[-1],
        )

        self.assertEqual(len(result.assessments), 4)

        # La variación entre martes y jueves abarca dos ruedas.
        expected_dates = {self.dates[1], self.dates[4]}

        self.assertEqual(set(result.iqr_results), expected_dates)


    def test_rejects_future_quotes(self):
        # Evaluamos el lunes, pero el historial ya contiene el martes.
        future_quote = replace(self.quote, trading_date=self.dates[1])

        with self.assertRaises(ValueError):
            assess_history(
                (self.quote, future_quote),
                self.calendar,
                confirmed_dates={self.dates[0]},
                as_of=self.dates[0],
            )

    def test_rejects_inconsistent_histories(self):
        second_quote = replace(self.quote, trading_date=self.dates[1])

        other_quote = replace(second_quote, instrument_id="DEMO-B")

        # Comprobamos duplicados, fechas desordenadas y acciones mezcladas.
        invalid_histories = (
            (self.quote, self.quote),
            (second_quote, self.quote),
            (self.quote, other_quote),
        )

        for quotes in invalid_histories:
            with self.subTest(quotes=quotes):
                with self.assertRaises(ValueError):
                    assess_history(
                        quotes,
                        self.calendar,
                        confirmed_dates=set(self.dates),
                        as_of=self.dates[-1],
                    )

    def test_counts_only_valid_sessions(self):
        quotes = (
            self.quote,
            replace(self.quote, trading_date=self.dates[1]),
            replace(self.quote, trading_date=self.dates[2], volume=0),
            replace(self.quote, trading_date=date(2026, 10, 24)),
        )

        result = assess_history(
            quotes,
            self.calendar,
            confirmed_dates={quote.trading_date for quote in quotes},
            as_of=date(2026, 10, 24),
        )

        # Solo cuentan la rueda válida y la válida con observaciones.
        self.assertEqual(result.count_valid_sessions(date(2026, 10, 24)), 2)

    def test_counts_sessions_within_last_twelve_months(self):
        dates = (
            date(2025, 10, 23),
            date(2025, 10, 24),
            date(2026, 10, 23),
            date(2026, 10, 26),
        )

        assessments = tuple(
            QuoteAssessment(
                replace(self.quote, trading_date=day),
                QuoteStatus.VALID,
            )
            for day in dates
        )

        history = HistoryAssessment(assessments, {})

        # Excluimos el límite inicial y las fechas posteriores a la evaluación.
        self.assertEqual(history.count_valid_sessions(date(2026, 10, 23)), 2)