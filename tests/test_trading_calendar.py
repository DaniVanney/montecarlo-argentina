import unittest
from dataclasses import replace
from datetime import date, datetime

from src.trading_calendar import TradingCalendar

class TestTradingCalendar(unittest.TestCase):
    """Comprueba la estructura y las fechas del calendario bursatil """

    def setUp(self):
        #Usamos un calendario ficticio de tres ruedas
        self.calendar = TradingCalendar(
            start_date = date(2026, 10, 19),
            end_date = date(2026, 10, 22),
            source_reference= "Calendario ficticio para pruebas",
            trading_dates = (date(2026, 10, 19), date(2026, 10, 20), date(2026, 10, 21),),
        )

    def test_accepts_valid_calendar(self):
        self.assertEqual(len(self.calendar.trading_dates), 3)
        self.assertEqual(self.calendar.start_date, date(2026, 10, 19))
        self.assertEqual(self.calendar.end_date, date(2026, 10, 22))

    def test_rejects_invalid_start_date(self):
        for value in ("2026-10-19", None, datetime(2026, 10, 19)):
            with self.subTest(value= value):
                with self.assertRaisesRegex(TypeError, "fecha inicial"):
                    replace(self.calendar, start_date = value)

    def test_rejects_invalid_end_date(self):
        for value in ("2026-10-22", None, datetime(2026, 10, 22)):
            with self.subTest(value =value):
                with self.assertRaisesRegex(TypeError, "fecha final"):
                    replace(self.calendar, end_date = value)

    def test_rejects_invalid_period(self):
        #La fecha final debe ser posterior al comienzo del periodo
        for value in (date(2026, 10, 19), date(2026, 10, 18)):
            with self.subTest(value = value):
                with self.assertRaisesRegex(ValueError, "anterior"):
                    replace(self.calendar, end_date = value)


    def test_rejects_invalid_source_reference(self):
        for value, error in (
            (None, TypeError),
            (123, TypeError),
            ("", ValueError),
            (" ", ValueError),
        ):
            with self.subTest(value= value):
                with self.assertRaisesRegex(error, "referencia"):
                    replace(self.calendar, source_reference= value)



    def test_rejects_invalid_trading_dates_container(self):
        #Una lista permitiría modificar las fechas después de crear el calendario
        dates = list(self.calendar.trading_dates)

        with self.assertRaisesRegex(TypeError, "tupla"):
            replace(self.calendar, trading_dates= dates)


    def test_rejects_invalid_trading_date(self):
        for value in ("2026-10-20", None, datetime(2026, 10, 20)):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TypeError, "fecha sin hora"):
                    replace(self.calendar, trading_dates=(value,))

    def test_rejects_dates_outside_period(self):
            #Probamos una fecha anterior al comienzo y el límite final esxluído
            for value in (date(2026, 10, 18), date(2026, 10, 22)):
                with self.subTest(value = value):
                    with self.assertRaisesRegex(ValueError, "fuera del"):
                        replace(self.calendar, trading_dates = (value,))



    def test_rejects_duplicate_trading_dates(self):
        dates= (
            date(2026, 10, 19),
            date(2026, 10, 20),
            date(2026, 10, 20),
        )

        with self.assertRaisesRegex(ValueError, "fecha repetida"):
            replace(self.calendar, trading_dates = dates)

    def test_rejects_unordered_dates(self):
        dates = (
            date(2026, 10, 19),
            date(2026, 10, 21),
            date(2026, 10, 20),
        )

        with self.assertRaisesRegex(ValueError, "fuera de orden"):
            replace(self.calendar, trading_dates= dates)



    def test_accepts_period_without_trading_dates(self):
        #El periodo comprende unicamente un sábado y un domingo
        calendar = replace(
            self.calendar,
            start_date = date(2026, 10, 17),
            end_date = date(2026, 10, 19),
            trading_dates = (),
        )
        self.assertEqual(calendar.trading_dates, ())