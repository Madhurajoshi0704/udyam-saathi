from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class CostLine(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    amount_inr: Decimal = Field(ge=0)


class CostingInput(BaseModel):
    """Everything she tells us about one product. Amounts are per batch unless named otherwise."""

    ingredients: list[CostLine] = Field(default_factory=list, max_length=30)
    fuel_per_batch_inr: Decimal = Field(default=Decimal("0"), ge=0)
    pieces_per_batch: int = Field(gt=0, le=10000)
    packaging_per_piece_inr: Decimal = Field(default=Decimal("0"), ge=0)
    one_time_costs: list[CostLine] = Field(default_factory=list, max_length=30)
    monthly_fixed_costs_inr: Decimal = Field(default=Decimal("0"), ge=0)
    price_per_piece_inr: Decimal = Field(gt=0)
    monthly_volume: int = Field(ge=0, le=1_000_000)
    working_capital_batches: int = Field(default=2, ge=0, le=60)
    # Her own time for one batch: making, packing and delivering. Optional, because the
    # money maths stands without it, but without it her work looks free.
    hours_per_batch: Decimal | None = Field(default=None, gt=0, le=48)

    @field_validator("price_per_piece_inr", "fuel_per_batch_inr", "packaging_per_piece_inr", "monthly_fixed_costs_inr")
    @classmethod
    def _two_decimals(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class Scenario(BaseModel):
    key: str                      # price_minus_10 | ingredients_plus_15 | volume_minus_30
    variable_cost_per_piece_inr: Decimal
    contribution_per_piece_inr: Decimal
    margin_pct: Decimal
    monthly_profit_inr: Decimal
    breakeven_units: int | None


class CostingResult(BaseModel):
    engine_version: str
    batch_cost_inr: Decimal
    variable_cost_per_piece_inr: Decimal
    contribution_per_piece_inr: Decimal
    margin_pct: Decimal
    one_time_total_inr: Decimal
    breakeven_units: int | None       # None when each piece loses money
    monthly_profit_inr: Decimal
    cash_needed_inr: Decimal
    hours_per_month: Decimal | None = None       # None when she gave no hours
    earning_per_hour_inr: Decimal | None = None  # monthly profit / hours; None without hours or volume
    scenarios: list[Scenario]
    warnings: list[str]

    def placeholders(self) -> dict[str, str]:
        """Values the LLM may refer to as {{name}}. Formatting happens here, in code."""
        from app.services.indian_numbers import format_inr_plain

        out = {
            "variable_cost_per_piece": format_inr_plain(self.variable_cost_per_piece_inr),
            "contribution_per_piece": format_inr_plain(self.contribution_per_piece_inr),
            "margin_pct": f"{self.margin_pct.normalize():f}%",
            "one_time_total": format_inr_plain(self.one_time_total_inr),
            "breakeven_units": str(self.breakeven_units) if self.breakeven_units is not None else "-",
            "monthly_profit": format_inr_plain(self.monthly_profit_inr),
            "cash_needed": format_inr_plain(self.cash_needed_inr),
        }
        if self.earning_per_hour_inr is not None:
            out["earning_per_hour"] = format_inr_plain(self.earning_per_hour_inr)
            out["hours_per_month"] = f"{self.hours_per_month.normalize():f}"
        for s in self.scenarios:
            out[f"{s.key}.monthly_profit"] = format_inr_plain(s.monthly_profit_inr)
            out[f"{s.key}.margin_pct"] = f"{s.margin_pct.normalize():f}%"
        return out
