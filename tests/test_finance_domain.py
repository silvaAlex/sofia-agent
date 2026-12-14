import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from src import config
from src.domain.finance import (
    Currency,
    FinancialResult,
    Money,
    Period,
    PeriodUnit,
    Rate,
    RateUnit,
    RoundingPolicy,
)


class FinanceDomainTests(unittest.TestCase):
    def test_base_dir_uses_repository_default_and_honors_environment_override(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(config._base_dir(), Path(config.__file__).resolve().parents[1])

        with patch.dict("os.environ", {"BASE_DIR": "/tmp/finance-data"}, clear=True):
            self.assertEqual(config._base_dir(), Path("/tmp/finance-data"))

    def test_money_uses_decimal_and_rounds_with_explicit_policy(self):
        half_up = Money(amount=Decimal("10.125"), currency=Currency.BRL)
        half_even = Money(
            amount=Decimal("10.125"),
            currency=Currency.BRL,
            rounding=RoundingPolicy.HALF_EVEN,
        )

        self.assertEqual(half_up.amount, Decimal("10.13"))
        self.assertEqual(half_even.amount, Decimal("10.12"))

    def test_money_rejects_non_finite_amounts_and_unknown_currency(self):
        for value in (Decimal("NaN"), Decimal("Infinity")):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Money(amount=value, currency="BRL")

        with self.assertRaises(ValidationError):
            Money(amount=Decimal("1.00"), currency="XYZ")

    def test_period_rejects_non_positive_or_unknown_units(self):
        with self.assertRaises(ValidationError):
            Period(count=0, unit=PeriodUnit.MONTH)

        with self.assertRaises(ValidationError):
            Period(count=1, unit="quarter")

    def test_rate_converts_fraction_and_percent_without_losing_period(self):
        month = Period(count=1, unit=PeriodUnit.MONTH)
        percentage = Rate(value=Decimal("12.5"), unit=RateUnit.PERCENT, period=month)
        fraction = Rate(value=Decimal("0.125"), unit=RateUnit.FRACTION, period=month)

        self.assertEqual(percentage.as_fraction(), Decimal("0.125"))
        self.assertEqual(fraction.as_percent(), Decimal("12.500"))
        self.assertEqual(percentage.period, month)

    def test_rate_rejects_negative_or_non_finite_values_and_invalid_units(self):
        month = {"count": 1, "unit": "month"}
        for value in (Decimal("-0.01"), Decimal("NaN"), Decimal("Infinity")):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Rate(value=value, unit="fraction", period=month)

        with self.assertRaises(ValidationError):
            Rate(value=Decimal("5"), unit="ratio", period=month)

    def test_result_requires_explicit_money_currency_and_period(self):
        result = FinancialResult(
            amount=Money(amount=Decimal("25"), currency="BRL"),
            period=Period(count=1, unit="year"),
        )

        self.assertEqual(result.amount.amount, Decimal("25.00"))
        self.assertEqual(result.period.unit, PeriodUnit.YEAR)


if __name__ == "__main__":
    unittest.main()
