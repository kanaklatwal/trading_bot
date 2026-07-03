# Trading Bot — Binance Futures Testnet (USDT-M)

A small CLI tool for placing MARKET, LIMIT, and STOP_LIMIT orders on
Binance's USDT-M Futures Testnet, with structured logging and input
validation.

## Project structure

```
trading_bot/
  bot/
    __init__.py
    client.py         # API layer: signing, HTTP calls, error translation
    orders.py         # order-building logic, request/response printing
    validators.py      # input validation, order type rules
    logging_config.py  # rotating file logger + console logger
  cli.py               # CLI entry point (argparse)
  logs/
    trading_bot.log    # created on first run
  requirements.txt
  README.md
```

The layering is deliberate:
- **`client.py`** only knows how to talk to Binance (sign requests, send
  them, parse responses, raise typed exceptions). It has no idea what a
  "LIMIT order" business rule is.
- **`validators.py`** only knows validation rules. No network code.
- **`orders.py`** is the glue: turns a validated order into Binance API
  params, calls the client, and prints/logs the outcome.
- **`cli.py`** only knows argparse and wiring the pieces together.

## Setup

### 1. Create a Binance Futures Testnet account

1. Go to https://testnet.binancefuture.com
2. Log in with a GitHub account (this is how the testnet handles auth).
3. Once logged in, go to **API Key** in the testnet dashboard and generate
   a testnet API key + secret. (These are separate from any real Binance
   account — testnet keys only work against the testnet base URL.)
4. Optional: use the **Faucet** on the testnet site to top up your testnet
   USDT balance so orders actually have margin to fill against.

### 2. Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Requires Python 3.9+ (uses `Decimal`, dataclasses, f-strings — nothing
exotic, but tested on 3.9–3.12).

### 3. Provide credentials

Either export environment variables:

```bash
export BINANCE_API_KEY="your_testnet_key"
export BINANCE_API_SECRET="your_testnet_secret"
```

or pass them per-command with `--api-key` / `--api-secret`.

## Usage

### Market order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

### Limit order

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 65000
```

### Stop-limit order (bonus third order type)

```bash
python cli.py --symbol BTCUSDT --side SELL --type STOP_LIMIT \
    --quantity 0.01 --price 60000 --stop-price 60500
```

### Other flags

- `--time-in-force {GTC,IOC,FOK}` — default `GTC`, used for LIMIT/STOP_LIMIT.
- `--verbose` — also echoes INFO/DEBUG logs to the console (the log file
  always captures full detail regardless of this flag).

### Example output

```
==================================================
ORDER REQUEST
==================================================
  symbol         : BTCUSDT
  side           : BUY
  order_type     : MARKET
  quantity       : 0.01
  time_in_force  : GTC
==================================================
ORDER RESPONSE
--------------------------------------------------
  orderId      : 3437891234
  status       : FILLED
  symbol       : BTCUSDT
  side         : BUY
  type         : MARKET
  executedQty  : 0.01
  avgPrice     : 65123.40
--------------------------------------------------
SUCCESS: order 3437891234 placed with status FILLED
```

### Exit codes

- `0` — order placed successfully
- `1` — order rejected by Binance, or a network/transport error occurred
- `2` — invalid input (bad CLI args, missing credentials) — no API call
  is made in this case

## Logging

Every run appends to `logs/trading_bot.log` (rotated at ~2MB, 5 backups
kept). Each entry includes:

- the outgoing request (method, URL, params — with the HMAC signature
  redacted, never logged in plaintext)
- the raw response status and body
- any network or API-level errors, with the Binance error code/message

The console only prints WARNING+ by default (order summaries/results are
printed separately via `print()`, not logging) so normal runs stay clean;
use `--verbose` to mirror INFO/DEBUG to the console too.

## Error handling

- **Invalid input** (bad symbol format, non-numeric quantity, missing
  price on a LIMIT order, etc.) is caught in `validators.py` before any
  network call is made, and reported as `INVALID INPUT: ...`.
- **API errors** (e.g. insufficient margin, invalid symbol, bad
  signature) are caught as `BinanceAPIError` and reported as
  `FAILED: Binance rejected the order (...)`, with the Binance error code
  logged.
- **Network errors** (timeouts, DNS failures, connection resets) are
  caught as `BinanceNetworkError` and reported similarly.

## Assumptions

- Only USDT-M Futures (base URL `https://testnet.binancefuture.com`,
  endpoint `/fapi/v1/order`) is in scope — no Spot or COIN-M support.
- Quantities/prices are passed as strings on the CLI and converted via
  `Decimal` (not `float`) to avoid floating-point precision issues when
  building the signed query string.
- The bot assumes the account already has a position mode / leverage
  configured that's sensible for the symbol being traded (it does not
  set leverage or margin type — that's out of scope for "place an
  order").
- `STOP_LIMIT` is implemented as Binance's `STOP` order type (a
  stop-limit, not stop-market) with both `price` and `stopPrice`.
- Log files are written locally to `logs/trading_bot.log`; they are not
  included in this repo since they contain timestamps and order IDs
  specific to a given run. Run the two commands above (or use your own
  testnet keys) to generate `logs/trading_bot.log` with a real MARKET and
  LIMIT order for submission — the file will accumulate both entries
  since logging appends by default.

## Bonus implemented

- **Third order type**: `STOP_LIMIT`, as shown above.
