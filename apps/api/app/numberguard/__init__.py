"""Number Guard: the ONLY place in UdyamSaathi that calculates money.

Pure Python, no I/O, Decimal everywhere. The LLM never computes a number;
it only explains the values this engine returns.
"""
from app.numberguard.engine import ENGINE_VERSION, compute, orders_to_unlock
from app.numberguard.models import CostingInput, CostingResult, CostLine

__all__ = ["ENGINE_VERSION", "compute", "orders_to_unlock", "CostingInput", "CostingResult", "CostLine"]
