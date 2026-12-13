import unittest
from datetime import date, datetime 

from src.corporate_actions import CorporateAction

class TestCorporateAction(unittest.TestCase):
    """Comprueba los datos de dividendos y desdoblamientos"""

    def setUp(self):
        self.instrument_id = "DEMO-A"
        self.event_date = date(2026, 5,5)

    def test_accepts_valid_events(self):
        #Un mismo día puede haber un dividendo y un desdoblamiento
        valid_events = (
            (93.38, None),
            (None, 2.0),
            (None, 0.5),
            (93.38, 2.0),
        )

        for dividend, split_ratio in valid_events:
            with self.subTest(dividend= dividend, split_ratio=split_ratio):
                event = CorporateAction(
                    self.instrument_id,
                    self.event_date,
                    dividend=dividend,
                    split_ratio = split_ratio
                )

                self.assertEqual(event.dividend, dividend)
                self.assertEqual(event.split_ratio, split_ratio)

    def test_rejects_missing_event(self):
        with self.assertRaises(ValueError):
            CorporateAction(self.instrument_id, self.event_date)

    def test_rejects_invalid_dividend(self):
        for value, error in (
            (0,ValueError),
            (-10, ValueError),
            (float("inf"), ValueError),
            (float("nan"), ValueError),
            ("10", TypeError),
            (True, TypeError),    
        ):

            with self.subTest(value= value):
                with self.assertRaises(error):
                    CorporateAction(self.instrument_id, self.event_date, dividend=value,)

    def test_rejects_invalid_split_ratio(self):
        for value, error in (
            (0, ValueError),
            (-2, ValueError),
            (float("inf"), ValueError),
            (float("nan"), ValueError),
            ("2", TypeError),
            (True, TypeError),
        ):
            with self.subTest(value=value):
                with self.assertRaises(error):
                    CorporateAction(self.instrument_id, self.event_date, split_ratio = value)


    def test_rejects_invalid_instrument_id(self):
        for value, error in (
            ("", ValueError),
            ("   ", ValueError),
            (None, TypeError),
            (123, TypeError),
        ):
            with self.subTest(value=value):
                with self.assertRaises(error):
                    CorporateAction(value, self.event_date, dividend=10.0)

    def test_rejects_invalid_event_date(self):
        # La fecha del evento no debe incluir una hora.
        for value in (None, "2026-05-05", datetime(2026, 5, 5)):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    CorporateAction(self.instrument_id, value, dividend=10.0)