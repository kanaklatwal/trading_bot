"""
cli.py

Command-line entry point for the trading bot.

Examples
--------
Market order:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

Limit order:
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 65000

Stop-limit order (bonus order type):
    python cli.py --symbol BTCUSDT --side SELL --type STOP_LIMIT \\
        --quantity 0.01 --price 60000 --stop-price 60500

Credentials are read from environment variables BINANCE_API_KEY /
BINANCE_API_SECRET, or from --api-key / --api-secret flags.
"""

from __future__ import annotations

import argparse
import os
import sys

from bot.client import FuturesTestnetClient
from bot.logging_config import setup_logging
from bot.orders import OrderExecutionError, place_order
from bot.validators import ValidationError, validate_order


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place MARKET / LIMIT / STOP_LIMIT orders on Binance Futures Testnet (USDT-M).",
    )
    parser.add_argument("--symbol", required=True, help="e.g. BTCUSDT")
    parser.add_argument(
        "--side", required=True, type=str.upper, choices=["BUY", "SELL"]
    )
    parser.add_argument(
        "--type", required=True, dest="order_type", type=str.upper,
        choices=["MARKET", "LIMIT", "STOP_LIMIT"],
    )
    parser.add_argument("--quantity", required=True, help="Order quantity, e.g. 0.01")
    parser.add_argument("--price", help="Required for LIMIT and STOP_LIMIT orders")
    parser.add_argument("--stop-price", dest="stop_price", help="Required for STOP_LIMIT orders")
    parser.add_argument(
        "--time-in-force", dest="time_in_force", default="GTC",
        choices=["GTC", "IOC", "FOK"], help="Default: GTC",
    )
    parser.add_argument(
        "--api-key", default=os.environ.get("BINANCE_API_KEY"),
        help="Defaults to BINANCE_API_KEY env var",
    )
    parser.add_argument(
        "--api-secret", default=os.environ.get("BINANCE_API_SECRET"),
        help="Defaults to BINANCE_API_SECRET env var",
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Also echo INFO/DEBUG logs to the console (file log always has full detail)",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logger = setup_logging(verbose=args.verbose)

    try:
        order = validate_order(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            time_in_force=args.time_in_force,
        )
    except ValidationError as exc:
        logger.error("Validation failed: %s", exc)
        print(f"INVALID INPUT: {exc}")
        return 2

    if not args.api_key or not args.api_secret:
        logger.error("Missing API credentials")
        print(
            "ERROR: API key/secret not provided. Set BINANCE_API_KEY / "
            "BINANCE_API_SECRET env vars, or pass --api-key/--api-secret."
        )
        return 2

    try:
        client = FuturesTestnetClient(args.api_key, args.api_secret)
    except ValueError as exc:
        print(f"ERROR: {exc}")
        return 2

    try:
        place_order(client, order)
    except OrderExecutionError:
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
