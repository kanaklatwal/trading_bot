"""
bot/orders.py

Turns a validated OrderRequest into a Binance API call, prints a clean
request/response summary, and logs the outcome.

This is the seam between the CLI (argparse) and the API client
(requests/HMAC signing) — the CLI never talks to `client.py` directly,
and `client.py` never knows anything about order "business rules"
(e.g. that STOP_LIMIT maps to Binance's "STOP" type).
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Dict

from .client import BinanceAPIError, BinanceNetworkError, FuturesTestnetClient
from .validators import OrderRequest

logger = logging.getLogger("trading_bot")


class OrderExecutionError(Exception):
    """Raised when order placement fails, wrapping the underlying cause."""


def _build_binance_params(order: OrderRequest) -> Dict[str, Any]:
    binance_type = "STOP" if order.order_type == "STOP_LIMIT" else order.order_type

    params: Dict[str, Any] = {
        "symbol": order.symbol,
        "side": order.side,
        "type": binance_type,
        "quantity": str(order.quantity),
    }

    if order.order_type in ("LIMIT", "STOP_LIMIT"):
        params["timeInForce"] = order.time_in_force
        params["price"] = str(order.price)

    if order.order_type == "STOP_LIMIT":
        params["stopPrice"] = str(order.stop_price)

    return params


def print_order_summary(order: OrderRequest) -> None:
    print("=" * 50)
    print("ORDER REQUEST")
    print("=" * 50)
    for k, v in asdict(order).items():
        if v is not None:
            print(f"  {k:15s}: {v}")
    print("=" * 50)


def print_order_response(response: Dict[str, Any]) -> None:
    print("ORDER RESPONSE")
    print("-" * 50)
    print(f"  orderId      : {response.get('orderId')}")
    print(f"  status       : {response.get('status')}")
    print(f"  symbol       : {response.get('symbol')}")
    print(f"  side         : {response.get('side')}")
    print(f"  type         : {response.get('type')}")
    print(f"  executedQty  : {response.get('executedQty')}")
    avg_price = response.get("avgPrice")
    if avg_price is not None:
        print(f"  avgPrice     : {avg_price}")
    print("-" * 50)


def place_order(client: FuturesTestnetClient, order: OrderRequest) -> Dict[str, Any]:
    """
    Place `order` via `client`.

    Prints the request summary, then either the response summary + a
    success message, or a clear failure message. Re-raises failures as
    OrderExecutionError so the CLI can return a non-zero exit code.
    """
    print_order_summary(order)
    params = _build_binance_params(order)
    logger.info("Placing order: %s", params)

    try:
        response = client.new_order(**params)
    except BinanceAPIError as exc:
        logger.error("Order rejected by Binance: %s", exc)
        print(f"FAILED: Binance rejected the order ({exc.message})")
        raise OrderExecutionError(str(exc)) from exc
    except BinanceNetworkError as exc:
        logger.error("Network error placing order: %s", exc)
        print(f"FAILED: network error while placing order ({exc})")
        raise OrderExecutionError(str(exc)) from exc

    print_order_response(response)
    print(f"SUCCESS: order {response.get('orderId')} placed with status {response.get('status')}")
    return response
