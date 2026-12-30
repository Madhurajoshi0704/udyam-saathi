"""The formulas. Every value is Decimal, rounded half-up to paise."""
import math
from decimal import ROUND_HALF_UP, Decimal

from app.numberguard.models import CostingInput, CostingResult, Scenario

ENGINE_VERSION = "ng-1.1.0"   # 1.1: her hours and earnings per hour
PAISE = Decimal("0.01")
PCT = Decimal("0.1")


def _r(x: Decimal) -> Decimal:
    return x.quantize(PAISE, rounding=ROUND_HALF_UP)


def _ceil_div(a: Decimal, b: Decimal) -> int:
    return int(math.ceil(a / b))


def _core(inp: CostingInput, price: Decimal, ingredient_factor: Decimal, volume: int):
    ingredients = sum((c.amount_inr for c in inp.ingredients), Decimal("0")) * ingredient_factor
    batch_cost = ingredients + inp.fuel_per_batch_inr
    variable = batch_cost / Decimal(inp.pieces_per_batch) + inp.packaging_per_piece_inr
    contribution = price - variable
    margin = (contribution / price * 100) if price > 0 else Decimal("0")
    one_time = sum((c.amount_inr for c in inp.one_time_costs), Decimal("0"))
    if contribution <= 0:
        breakeven = None
    elif one_time == 0:
        breakeven = 0
    else:
        breakeven = _ceil_div(one_time, contribution)
    monthly_profit = contribution * volume - inp.monthly_fixed_costs_inr
    return batch_cost, variable, contribution, margin, one_time, breakeven, monthly_profit


def compute(inp: CostingInput) -> CostingResult:
    batch_cost, variable, contribution, margin, one_time, breakeven, monthly_profit = _core(
        inp, inp.price_per_piece_inr, Decimal("1"), inp.monthly_volume
    )
    cash_needed = one_time + batch_cost * inp.working_capital_batches + inp.packaging_per_piece_inr * inp.pieces_per_batch * inp.working_capital_batches

    # Her time: batches a month x hours per batch. Earnings per hour use the monthly profit,
    # so they already include fixed costs. With no hours or no sales we say nothing.
    hours = earning_per_hour = None
    if inp.hours_per_batch is not None and inp.monthly_volume > 0:
        raw = inp.hours_per_batch * Decimal(inp.monthly_volume) / Decimal(inp.pieces_per_batch)
        hours = raw.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        earning_per_hour = _r(monthly_profit / raw)

    warnings: list[str] = []
    if contribution <= 0:
        warnings.append("price_below_cost")
    elif margin < 20:
        warnings.append("thin_margin")
    if inp.monthly_volume == 0:
        warnings.append("no_volume")

    scenarios = []
    for key, price, factor, vol in (
        ("price_minus_10", inp.price_per_piece_inr * Decimal("0.9"), Decimal("1"), inp.monthly_volume),
        ("ingredients_plus_15", inp.price_per_piece_inr, Decimal("1.15"), inp.monthly_volume),
        ("volume_minus_30", inp.price_per_piece_inr, Decimal("1"), int(Decimal(inp.monthly_volume) * Decimal("0.7"))),
    ):
        _, v, c, m, _, be, mp = _core(inp, price, factor, vol)
        scenarios.append(
            Scenario(
                key=key,
                variable_cost_per_piece_inr=_r(v),
                contribution_per_piece_inr=_r(c),
                margin_pct=m.quantize(PCT, rounding=ROUND_HALF_UP),
                monthly_profit_inr=_r(mp),
                breakeven_units=be,
            )
        )

    return CostingResult(
        engine_version=ENGINE_VERSION,
        batch_cost_inr=_r(batch_cost),
        variable_cost_per_piece_inr=_r(variable),
        contribution_per_piece_inr=_r(contribution),
        margin_pct=margin.quantize(PCT, rounding=ROUND_HALF_UP),
        one_time_total_inr=_r(one_time),
        breakeven_units=breakeven,
        monthly_profit_inr=_r(monthly_profit),
        cash_needed_inr=_r(cash_needed),
        hours_per_month=hours,
        earning_per_hour_inr=earning_per_hour,
        scenarios=scenarios,
        warnings=warnings,
    )


def orders_to_unlock(item_cost_inr: Decimal, contribution_per_order_inr: Decimal) -> int | None:
    """'Buy the second steamer after N orders.' None if each order loses money."""
    if contribution_per_order_inr <= 0:
        return None
    return _ceil_div(item_cost_inr, contribution_per_order_inr)
