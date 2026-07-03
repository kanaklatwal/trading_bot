"""
bot/client.py

Thin wrapper around the Binance USDT-M Futures Testnet REST API.

Responsibilities:
  - HMAC-SHA256 request signing
  - sending signed/unsigned requests over HTTPS
  - structured logging of every outgoing request and incoming response
  - translating transport/HTTP errors into a small set of typed exceptions,
    so callers (bot/orders.py) never have to deal with `requests` directly

This talks to the REST API directly (rather than via python-binance) so
the whole request/response/signing path is visible and easy to review.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot")


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-200 response with an error payload."""

    def __init__(self, status_code: int, code: Optional[int], message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {status_code} (code={code}): {message}")


class BinanceNetworkError(Exception):
    """Raised for connection errors, timeouts, or malformed (non-JSON) responses."""


class FuturesTestnetClient:
    """Minimal REST client for Binance USDT-M Futures Testnet."""

    BASE_URL = "https://testnet.binancefuture.com"
    RECV_WINDOW_MS = 5000
    TIMEOUT_S = 10

    def __init__(self, api_key: str, api_secret: str, base_url: Optional[str] = None):
        if not api_key or not api_secret:
            raise ValueError("API key and secret must not be empty")
        self.api_key = api_key
        self.api_secret = api_secret.encode()
        self.base_url = base_url or self.BASE_URL
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    # ---------- low level helpers ----------

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        signed = dict(params)
        signed["timestamp"] = int(time.time() * 1000)
        signed["recvWindow"] = self.RECV_WINDOW_MS
        query = urlencode(signed, doseq=True)
        signature = hmac.new(self.api_secret, query.encode(), hashlib.sha256).hexdigest()
        signed["signature"] = signature
        return signed

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        params = params or {}
        if signed:
            params = self._sign(params)

        logger.info("REQUEST %s %s params=%s", method, url, _redact(params))

        try:
            response = self.session.request(method, url, params=params, timeout=self.TIMEOUT_S)
        except requests.exceptions.RequestException as exc:
            logger.error("NETWORK ERROR %s %s: %s", method, url, exc)
            raise BinanceNetworkError(str(exc)) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            logger.error("BAD RESPONSE BODY %s %s: %s", method, url, response.text[:500])
            raise BinanceNetworkError(f"Non-JSON response: {response.text[:200]}") from exc

        if response.status_code != 200:
            code = payload.get("code") if isinstance(payload, dict) else None
            message = payload.get("msg") if isinstance(payload, dict) else str(payload)
            logger.error(
                "RESPONSE ERROR %s %s status=%s code=%s msg=%s",
                method, url, response.status_code, code, message,
            )
            raise BinanceAPIError(response.status_code, code, message)

        logger.info("RESPONSE %s %s status=%s body=%s", method, url, response.status_code, payload)
        return payload

    # ---------- endpoints used by this bot ----------

    def ping(self) -> Dict[str, Any]:
        """GET /fapi/v1/ping — connectivity check, no auth required."""
        return self._request("GET", "/fapi/v1/ping")

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Look up exchange info for a symbol (used for optional pre-flight checks)."""
        data = self._request("GET", "/fapi/v1/exchangeInfo")
        for s in data.get("symbols", []):
            if s.get("symbol") == symbol.upper():
                return s
        return None

    def new_order(self, **params: Any) -> Dict[str, Any]:
        """POST /fapi/v1/order — place a new order (MARKET, LIMIT, STOP, ...)."""
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """GET /fapi/v1/order — query an existing order's status."""
        return self._request(
            "GET", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )


def _redact(params: Dict[str, Any]) -> Dict[str, Any]:
    """Never write the signature (or raw secret) to the log file."""
    redacted = dict(params)
    if "signature" in redacted:
        redacted["signature"] = "***REDACTED***"
    return redacted
