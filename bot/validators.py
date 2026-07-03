"""
bot/validators.py

Pure input validation, no network calls. Keeping this separate means:
  - bad input is rejected before it burns a rate-limit slot or hits the API
  - it's trivial to unit test in isolation
  - the CLI layer and the orders layer both stay simple
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

SYMBOL_RE = re.compile(r"^[A-Z0-9]{5,20}$")
VALID_SIDES = {"BUY", "SELL"}
VALID_TYPES = {"MARKET", "LIMIT", "STOP_LIMIT"}
VALID_TIF = {"GTC", "IOC", "FOK"}


class ValidationError(ValueError):
    """Raised when CLI input fails validation."""


@dataclass
class OrderRequest:
    symbol: str
    side: str
    order_type: str
    quantity: Decimal
    price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = None
    time_in_force: str = "GTC"


def _to_positive_decimal(value: str, field: str) -> Decimal:
    try:
        d = Decimal(value)
    except (InvalidOperation, TypeError) as exc:
        raise ValidationError(f"{field} must be a valid number, got {value!r}") from exc
    if d <= 0:
        raise ValidationError(f"{field} must be > 0, got {value}")
    return d


def validate_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
    time_in_force: str = "GTC",
) -> OrderRequest:
    symbol = (symbol or "").upper().strip()
    side = (side or "").upper().strip()
    order_type = (order_type or "").upper().strip()
    time_in_force = (time_in_force or "GTC").upper().strip()

    if not SYMBOL_RE.match(symbol):
        raise ValidationError(f"Invalid symbol {symbol!r}. Expected something like BTCUSDT.")

    if side not in VALID_SIDES:
        raise ValidationError(f"side must be one of {sorted(VALID_SIDES)}, got {side!r}")

    if order_type not in VALID_TYPES:
        raise ValidationError(f"type must be one of {sorted(VALID_TYPES)}, got {order_type!r}")

    if time_in_force not in VALID_TIF:
        raise ValidationError(f"time_in_force must be one of {sorted(VALID_TIF)}, got {time_in_force!r}")

    qty = _to_positive_decimal(quantity, "quantity")

    price_dec = None
    stop_price_dec = None

    if order_type == "LIMIT":
        if price is None:
            raise ValidationError("price is required for LIMIT orders")
        price_dec = _to_positive_decimal(price, "price")

    if order_type == "STOP_LIMIT":
        if price is None or stop_price is None:
            raise ValidationError("price and stop_price are both required for STOP_LIMIT orders")
        price_dec = _to_positive_decimal(price, "price")
        stop_price_dec = _to_positive_decimal(stop_price, "stop_price")

    return OrderRequest(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=qty,
        price=price_dec,
        stop_price=stop_price_dec,
        time_in_force=time_in_force,
    )
