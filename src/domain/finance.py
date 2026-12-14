from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class Currency(str, Enum):
    BRL = "BRL"
    EUR = "EUR"
    USD = "USD"


class RoundingPolicy(str, Enum):
    HALF_UP = "ROUND_HALF_UP"
    HALF_EVEN = "ROUND_HALF_EVEN"
    DOWN = "ROUND_DOWN"
    UP = "ROUND_UP"


class PeriodUnit(str, Enum):
    DAY = "day"
    MONTH = "month"
    YEAR = "year"


class RateUnit(str, Enum):
    FRACTION = "fraction"
    PERCENT = "percent"


class DomainModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Period(DomainModel):
    count: StrictInt = Field(gt=0)
    unit: PeriodUnit


class Money(DomainModel):
    amount: Decimal
    currency: Currency
    rounding: RoundingPolicy = RoundingPolicy.HALF_UP

    @field_validator("amount")
    @classmethod
    def amount_must_be_finite(cls, amount: Decimal) -> Decimal:
        if not amount.is_finite():
            raise ValueError("amount must be finite")
        return amount

    @model_validator(mode="after")
    def round_to_currency_precision(self) -> "Money":
        try:
            rounded = self.amount.quantize(
                Decimal("0.01"),
                rounding=self.rounding.value,
            )
        except ArithmeticError as error:
            raise ValueError("amount cannot be represented in the currency precision") from error
        object.__setattr__(self, "amount", rounded)
        return self


class Rate(DomainModel):
    value: Decimal = Field(ge=0)
    unit: RateUnit
    period: Period

    @field_validator("value")
    @classmethod
    def value_must_be_finite(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("rate must be finite")
        return value

    def as_fraction(self) -> Decimal:
        if self.unit is RateUnit.PERCENT:
            return self.value / Decimal("100")
        return self.value

    def as_percent(self) -> Decimal:
        if self.unit is RateUnit.FRACTION:
            return self.value * Decimal("100")
        return self.value


class FinancialResult(DomainModel):
    amount: Money
    period: Period
