import unittest
from datetime import date, datetime
from dataclasses import replace
from pathlib import Path

from src.market_data import (
    DailyQuote,
    PriceChange,
    check_duplicate_quotes,
    check_quote_order,
    find_missing_dates,
    find_missing_quotes,
    find_zero_volume_quotes,
    find_unknown_volume_quotes,
    find_repeated_closes,
    find_flat_quotes,
    calculate_price_change,
    calculate_price_changes,
    find_non_consecutive_changes,
)
from src.trading_calendar import TradingCalendar
from src.trading_calendar_io import load_trading_calendar

class TestDailyQuote(unittest.TestCase):
    """Comprueba la coherencia de los precios de una cotización diaria """

    def test_accepts_valid_prices(self):
        quote = DailyQuote(
            instrument_id= "DEMO-A",
            trading_date=date(2026, 10, 20),
            currency = "ARS",
            open_price = 100.0,
            high_price= 110.0,
            low_price = 95.0,
            close_price = 108.0,
            volume =1000,
        )

        self.assertEqual(quote.close_price, 108.0)

    def test_rejects_inconsistent_prices(self):
        #Casa caso contiene apertura, máximo, mínimo y cierre, en ese orden
        invalid_prices = ((100.0, 90.0, 95.0, 100.0), #El mínimo supera al máximo
                          (115.0, 110.0, 95.0, 108.0), #La apertura supera al máximo
                          (100.0, 110.0, 95.0, 90.0), # El cierre queda debajo del mínimo
                          )

        for opening, high, low, closing in invalid_prices:
            with self.subTest(prices=(opening, high, low, closing)):
                with self.assertRaises(ValueError):
                    DailyQuote( 
                        instrument_id="DEMO-A",
                        trading_date = date(2026, 10,20),
                        currency="ARS",
                        open_price = opening,
                        high_price = high,
                        low_price = low,
                        close_price = closing,
                        volume =1000,
                    )

    def test_rejects_non_numeric_prices(self):
        for position in range(4):
            for invalid_value in ("100", None, True):
                # Modificamos un solo precio para identificar el origen del error.
                prices = [100.0, 110.0, 95.0, 108.0]
                prices[position] = invalid_value

                with self.subTest(position=position, value=invalid_value):
                    with self.assertRaisesRegex(TypeError, "Los precios deben ser números"):
                        DailyQuote(
                            instrument_id="DEMO-A",
                            trading_date=date(2026, 10, 20),
                            currency="ARS",
                            open_price=prices[0],
                            high_price=prices[1],
                            low_price=prices[2],
                            close_price=prices[3],
                            volume=1000,
                        )


    def test_rejects_non_positive_or_non_finite_prices(self):
        for position in range(4):
            for invalid_value in (0, -1, float("inf"), float("nan")):
                prices = [100.0, 110.0, 95.0, 108.0]
                prices[position] = invalid_value

                with self.subTest(position= position, value = invalid_value):
                    with self.assertRaisesRegex(ValueError, "positivos y finitos"):
                        DailyQuote(instrument_id= "DEMO-A",
                                   trading_date = date(2026, 10, 20),
                                   currency= "ARS",
                                   open_price = prices[0],
                                   high_price = prices[1],
                                   low_price = prices[2],
                                   close_price = prices[3],
                                   volume =1000,
                                   )

    def make_quote_with_volume(self, volume):
        #Usamos siempre los mismos precios para que no solo cambie el volumen
        return DailyQuote(
            instrument_id= "DEMO-A",
            trading_date = date(2026, 10,20),
            currency = "ARS",
            open_price= 100.0,
            high_price = 110.0,
            low_price = 95.0,
            close_price = 108.0,
            volume = volume,
        )

    def test_preserves_reported_or_missing_volume(self):
        for volume in (1000, 0, None):
            quote = self.make_quote_with_volume(volume)
            self.assertEqual(quote.volume, volume)

    def test_rejects_non_integer_volume (self):
        for volume in ("1000", 1.5, True):
            with self.subTest(volume= volume):
                with self.assertRaises(TypeError):
                    self.make_quote_with_volume(volume)

    def test_rejects_negative_volume(self):
        with self.assertRaises(ValueError):
            self.make_quote_with_volume(-1)


    def test_finds_zero_volume_quotes(self):
        first = self.make_quote_with_volume(1000)
        second = replace(first, trading_date = date(2026, 10, 21), volume =0)
        third = replace(first, trading_date = date(2026, 10, 22), volume =0)

        #Comprobamos que se detecten todas las ruedas con volumen cero
        result = find_zero_volume_quotes((first, second, third))
        self.assertEqual(result, (second, third))

    def test_excludes_unknown_volume(self):
        quote = self.make_quote_with_volume(None)
        result = find_zero_volume_quotes((quote,))

        self.assertEqual(result, ())

    def test_accepts_empty_history_for_zero_volume(self):
        result = find_zero_volume_quotes(())
        self.assertEqual(result, ())

    def test_finds_unknown_volume_quotes(self):
        first = self.make_quote_with_volume(1000)
        second = replace(first, trading_date = date(2026, 10, 21), volume= None)
        third = replace(first, trading_date = date(2026, 10, 22),  volume= None)

        #Recuperamos las dos cotizaciones cuyo volume desconocemos
        result = find_unknown_volume_quotes((first, second, third))
        self.assertEqual(result, (second, third))

    def test_rejects_excludes_zero_volume(self):
        quote = self.make_quote_with_volume(0)
        result = find_unknown_volume_quotes((quote,))
        self.assertEqual(result, ())

    def test_accepts_empty_history_for_unknown_volume(self):
        result = find_unknown_volume_quotes(())
        self.assertEqual(result,())


    def test_finds_repeated_closes(self):
        first= self.make_quote_with_volume(1000)
        second = replace(first, trading_date = date(2026, 10, 21), volume= 500)
        third = replace(first, trading_date = date(2026, 10, 22), volume = 0)

        #El cierre puede repetirse independientemente del volumen negociado
        result = find_repeated_closes((first, second, third))
        self.assertEqual(result, (second, third))

    def test_compares_closes_by_instrument(self):
        first = self.make_quote_with_volume(1000)
        other = replace(first, instrument_id ="DEMO-B", close_price = 105.0)
        second = replace(first, trading_date = date(2026, 10, 21))
        #Comparamos cada acción con su propio cierre anterior
        result =find_repeated_closes((first, other, second))
        self.assertEqual(result,(second,))

    def test_ignores_different_closes(self):
        first = self.make_quote_with_volume(1000)
        second = replace(first, trading_date = date(2026, 10, 21), close_price = 105.0)
        result = find_repeated_closes((first, second))
        self.assertEqual(result, ())

    def test_finds_flat_quotes(self):
        first = self.make_quote_with_volume(1000)
        #Simulamos una rueda en la que todas las operaciones tuvieron el mismo precio
        second = replace(
            first,
            trading_date = date(2026, 10, 21),
            open_price = 105.0,
            high_price = 105.0,
            low_price = 105.0,
            close_price = 105.0,
        )
        third= replace(second, trading_date = date(2026, 10, 22), volume =0)
        fourth = replace(second, trading_date = date(2026, 10, 23), volume = None)
        result = find_flat_quotes((first, second, third, fourth))
        self.assertEqual(result, (second, third, fourth))

    def test_ignores_quotes_with_intraday_variation(self):
        quote = self.make_quote_with_volume(1000)

        #La apertura y el cierre coinciden, pero el precio varió durante la rueda
        quote = replace(quote, close_price= 100.0)
        result = find_flat_quotes((quote,))

        self.assertEqual(result, ())

    def test_accepts_empty_history_for_flat_quotes(self):
        result = find_flat_quotes(())
        self.assertEqual(result, ())

    def test_calculates_price_change(self):
        previous = self.make_quote_with_volume(1000)

        # Partimos de un cierre de 108 pesos y probamos distintos escenarios.
        for closing, expected in (
            (109.08, 1.0),
            (99.90, -7.5),
            (108.0, 0.0),
        ):
            with self.subTest(closing=closing):
                current = replace(
                    previous,
                    trading_date=date(2026, 10, 21),
                    close_price=closing,
                )

                result = calculate_price_change(previous, current)

                self.assertAlmostEqual(result, expected)

    def test_rejects_price_change_between_different_instruments(self):
        previous = self.make_quote_with_volume(1000)

        current = replace(
            previous,
            instrument_id="DEMO-B",
            trading_date=date(2026, 10, 21),
        )

        with self.assertRaisesRegex(ValueError, "mismo instrumento"):
            calculate_price_change(previous, current)

    def test_rejects_price_change_with_invalid_dates(self):
        previous = self.make_quote_with_volume(1000)

        # Probamos una cotización de la misma fecha y otra anterior.
        for day in (date(2026, 10, 20), date(2026, 10, 19)):
            with self.subTest(day=day):
                current = replace(previous, trading_date=day)

                with self.assertRaisesRegex(ValueError, "fecha más antigua"):
                    calculate_price_change(previous, current)

    def test_calculates_price_changes_for_history(self):
        first = replace(self.make_quote_with_volume(1000), close_price=100.0)
        second = replace(first, trading_date=date(2026, 10, 21), close_price=110.0)
        third = replace(first, trading_date=date(2026, 10, 22), close_price=99.0)

        changes = calculate_price_changes((first, second, third))

        # Tres cotizaciones consecutivas generan dos variaciones.
        expected = (
            PriceChange("DEMO-A", date(2026, 10, 20), date(2026, 10, 21), 10.0),
            PriceChange("DEMO-A", date(2026, 10, 21), date(2026, 10, 22), -10.0),
        )

        self.assertEqual(changes, expected)

    def test_calculates_changes_by_instrument(self):
        first = replace(self.make_quote_with_volume(1000), close_price=100.0)
        other = replace(first, instrument_id="DEMO-B", close_price=105.0)

        second = replace(first, trading_date=date(2026, 10, 21), close_price=110.0)
        other_second = replace(other, trading_date=date(2026, 10, 21))

        # Cada acción debe conservar su propio cierre de referencia.
        changes = calculate_price_changes((first, other, second, other_second))

        self.assertEqual(len(changes), 2)

        self.assertEqual(changes[0].instrument_id, "DEMO-A")
        self.assertAlmostEqual(changes[0].percentage_change, 10.0)

        self.assertEqual(changes[1].instrument_id, "DEMO-B")
        self.assertAlmostEqual(changes[1].percentage_change, 0.0)

    def test_returns_no_changes_for_empty_history(self):
        changes = calculate_price_changes(())

        self.assertEqual(changes, ())

    def test_returns_no_changes_for_single_quote(self):
        quote = self.make_quote_with_volume(1000)

        # Necesitamos al menos dos cierres para calcular una variación.
        changes = calculate_price_changes((quote,))

        self.assertEqual(changes, ())


    def test_rejects_invalid_instrument_id(self):
        quote = self.make_quote_with_volume(1000)

        for value, expected_error in (
            (123, TypeError),
            ("", ValueError),
            (" ", ValueError),
        ):
            with self.subTest(value= value):
                with self.assertRaises(expected_error):
                    replace(quote, instrument_id = value)

    def test_rejects_invalid_trading_date(self):
        quote = self.make_quote_with_volume(1000)

        #Probamos una fecha escrita como texto y otra que incluye la hora.
        for value in ("2026-10-20", datetime(2026, 10,20,12,0)):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    replace(quote, trading_date=value)

    def test_rejects_invalid_currency(self):
        quote = self.make_quote_with_volume(1000)

        for value, expected_error in (
            (None, TypeError),
            ("USD", ValueError),
        ):
            with self.subTest(value=value):
                with self.assertRaises(expected_error):
                    replace(quote, currency = value)

    def test_accepts_quotes_for_different_instruments_or_dates(self):
        quote = self.make_quote_with_volume(1000)
        other_instrument = replace(quote, instrument_id = "DEMO-B")
        next_day = replace(quote, trading_date = date(2026, 10, 21))

        #Las tres cotizaciones tiene el mismo cierre y las tres son válidas
        check_duplicate_quotes((quote, other_instrument, next_day))

    def test_rejects_duplicate_quotes_for_same_instruement_and_date(self):
        quote = self.make_quote_with_volume(1000)
        other_instrument = replace(quote, instrument_id= "DEMO-B")

        for closing in (quote.close_price, 107.0):
            with self.subTest(closing=closing):
                duplicate = replace(quote, close_price= closing)

                #El duplicado también debe detectase si hay otra fila en el medio
                with self.assertRaises(ValueError):
                    check_duplicate_quotes((quote, other_instrument, duplicate))

    def test_accepts_chronological_order_by_instrument(self):
        quote = self.make_quote_with_volume(1000)

        other_instrument = replace(quote, instrument_id = "DEMO-B", trading_date= date(2026, 10, 19),)

        next_day = replace(quote, trading_date = date(2026, 10, 21))

        #Las fechas de cada acción mantienen su propio orden
        check_quote_order((quote, other_instrument, next_day))

    def test_rejects_out_of_order_quotes(self):
        quote = self.make_quote_with_volume(1000)
        other_instrument = replace(quote, instrument_id ="DEMO-B")
        previous_day = replace(quote, trading_date = date(2026, 10, 19))

        #El retroceso debe detectase aunque haya otra acción en el medio
        with self.assertRaisesRegex(ValueError, "fuera de orden"):
            check_quote_order((quote, other_instrument, previous_day))

class TestMissingDates(unittest.TestCase):
    """Comprueba la detección de cotización faltantes"""

    def setUp(self):
        #Simulamos tres ruedas consecutivas de negociación
        self.expected_dates = {
            date(2026, 10, 19),
            date(2026, 10, 20),
            date(2026, 10, 21),
        }

    def test_accepts_complete_history(self):
        quote_dates = self.expected_dates.copy()
        missing_dates = find_missing_dates(self.expected_dates, quote_dates)
        self.assertEqual(missing_dates, ())

    def test_finds_missing_dates(self):
        quote_dates = {
            date(2026, 10, 19),
            date(2026, 10, 21),
        }

        missing_dates = find_missing_dates(self.expected_dates, quote_dates)
        self.assertEqual(missing_dates, (date(2026, 10, 20),))

    def test_returns_missing_dates_in_order(self):
        quote_dates = {date(2026, 10, 20)}
        missing_dates = find_missing_dates(self.expected_dates, quote_dates)

        self.assertEqual(missing_dates, (date(2026, 10, 19), date(2026, 10, 21)),)

    def test_finds_all_dates_when_history_is_empty(self):
        #Si no recibimos cotizaciones, faltan todas las fechas previstas
        missing_dates = find_missing_dates(self.expected_dates, set())
        self.assertEqual(missing_dates, tuple(sorted(self.expected_dates)))

class TestMissingQuotes(unittest.TestCase):
    """Comprueba las cotizaciones recibidas contra el calendario bursátil"""

    def setUp(self):
        path = Path(__file__).parent / "fixtures" / "trading_calendar_example.json"

        self.calendar = load_trading_calendar(path)
        self.quote = DailyQuote(instrument_id="DEMO-A",
                                trading_date = date(2026, 10, 19),
                                currency= "ARS",
                                open_price = 100.0,
                                high_price = 110.0,
                                low_price =95.0,
                                close_price= 108.0,
                                volume = 1000,)

    def test_accepts_complete_history(self):
        #Creamos una cotización para cada rueda prevista
        quotes = tuple(
            replace(self.quote, trading_date = day)
            for day in self.calendar.trading_dates
        )

        missing = find_missing_quotes(quotes, 
                                      self.calendar,
                                      "DEMO-A",
                                      date(2026, 10, 19),
                                      date(2026, 10, 24),)
        self.assertEqual(missing, ())


    def test_finds_missing_quote_for_instrument(self):
        # DEMO-B tiene una cotización para el día en que falta la de DEMO-A.
        quotes = (
            self.quote,
            replace(
                self.quote,
                instrument_id="DEMO-B",
                trading_date=date(2026, 10, 20),
            ),
            replace(self.quote, trading_date=date(2026, 10, 21)),
        )

        missing = find_missing_quotes(
            quotes,
            self.calendar,
            "DEMO-A",
            date(2026, 10, 19),
            date(2026, 10, 22),
        )

        self.assertEqual(missing, (date(2026, 10, 20),))

    def test_rejects_invalid_period(self):
        start_date = date(2026, 10, 20)

        #Probamos fechas iguales y un período con las fechas invertidas
        for end_date in (date(2026, 10, 20), date(2026, 10, 19)):
            with self.subTest(end_date =end_date):
                with self.assertRaisesRegex(ValueError, "anterior"):
                    find_missing_quotes((self.quote,), self.calendar, "DEMO-A", start_date, end_date,)

    def test_rejects_period_outside_calendar(self):
        # Consultamos fechas anteriores y posteriores al calendario disponible.
        periods = (
            (date(2026, 10, 18), date(2026, 10, 22)),
            (date(2026, 10, 20), date(2026, 10, 25)),
        )

        for start_date, end_date in periods:
            with self.subTest(start_date=start_date, end_date=end_date):
                with self.assertRaisesRegex(ValueError, "no cubre"):
                    find_missing_quotes(
                        (self.quote,),
                        self.calendar,
                        "DEMO-A",
                        start_date,
                        end_date,
                    )

    def test_finds_missing_quotes_when_history_is_empty(self):
        #Solo deben aparecer las ruedas comprendidas en la consulta
        missing = find_missing_quotes(
            (),
            self.calendar,
            "DEMO-A",
            date(2026, 10, 20),
            date(2026, 10, 22),
        )
        expected = (
            date(2026, 10, 20),
            date(2026, 10, 21)
        )
        self.assertEqual(missing, expected)

class TestNonConsecutiveChanges(unittest.TestCase):
    """Comprueba la continuidad entre las ruedas de cada variación."""

    def setUp(self):
        # Incluimos un fin de semana para comprobar el salto del viernes al lunes.
        self.calendar = TradingCalendar(
            start_date=date(2026, 10, 16),
            end_date=date(2026, 10, 23),
            source_reference="Calendario ficticio para pruebas",
            trading_dates=(
                date(2026, 10, 16),
                date(2026, 10, 19),
                date(2026, 10, 20),
                date(2026, 10, 21),
                date(2026, 10, 22),
            ),
        )

    def test_accepts_consecutive_trading_dates(self):
        # El lunes es la siguiente rueda después del viernes.
        changes = (
            PriceChange("DEMO-A", date(2026, 10, 16), date(2026, 10, 19), 5.0),
            PriceChange("DEMO-A", date(2026, 10, 19), date(2026, 10, 20), 2.0),
        )

        result = find_non_consecutive_changes(changes, self.calendar)

        self.assertEqual(result, ())

    def test_finds_non_consecutive_changes(self):
        first = PriceChange("DEMO-A", date(2026, 10, 16), date(2026, 10, 19), 5.0)
        second = PriceChange("DEMO-A", date(2026, 10, 19), date(2026, 10, 21), 8.0)
        third = PriceChange("DEMO-B", date(2026, 10, 19), date(2026, 10, 22), -3.0)

        changes = (first, second, third)

        # Las dos últimas variaciones abarcan más de una rueda.
        result = find_non_consecutive_changes(changes, self.calendar)

        self.assertEqual(result, (second, third))

    def test_rejects_dates_outside_calendar(self):
        # Probamos una fecha fuera del período y un domingo.
        periods = (
            (date(2026, 10, 15), date(2026, 10, 16)),
            (date(2026, 10, 16), date(2026, 10, 18)),
        )

        for previous, current in periods:
            with self.subTest(previous=previous, current=current):
                change = PriceChange("DEMO-A", previous, current, 2.0)

                with self.assertRaisesRegex(ValueError, "no figura"):
                    find_non_consecutive_changes((change,), self.calendar)

    def test_rejects_invalid_date_order(self):
        previous = date(2026, 10, 20)

        for current in (date(2026, 10, 20), date(2026, 10, 19)):
            with self.subTest(current=current):
                change = PriceChange("DEMO-A", previous, current, 2.0)

                with self.assertRaisesRegex(ValueError, "preceder"):
                    find_non_consecutive_changes((change,), self.calendar)

    def test_accepts_empty_changes(self):
        result = find_non_consecutive_changes((), self.calendar)

        self.assertEqual(result, ())