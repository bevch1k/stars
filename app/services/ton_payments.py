import time
from typing import Any
from urllib.parse import urlencode

import httpx

TONAPI_BASE_URL = "https://tonapi.io/v2"
USDT_DECIMALS = 6
TON_DECIMALS = 9

_rate_cache: dict[str, tuple[float, float]] = {}
_raw_address_cache: dict[str, str] = {}
_http_client: httpx.AsyncClient | None = None
RATE_CACHE_TTL_SECONDS = 60.0
EVENTS_FETCH_LIMIT = 50


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=10.0)
    return _http_client


async def close_http_client() -> None:
    """Close shared HTTP client on application shutdown."""
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
        _http_client = None


def _build_headers(tonapi_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tonapi_key}"} if tonapi_key else {}


def build_wallet_transfer_urls(
    recipient_wallet: str,
    amount_units: int,
    memo_code: str,
    jetton_master: str | None = None,
) -> dict[str, str]:
    """Build transfer links for Tonkeeper, Gram Wallet (ton://), and Telegram Wallet."""
    params: dict[str, str] = {
        "amount": str(amount_units),
        "text": memo_code,
    }
    if jetton_master:
        params["jetton"] = jetton_master
    query = urlencode(params)
    return {
        "tonkeeper": f"https://app.tonkeeper.com/transfer/{recipient_wallet}?{query}",
        "gram_wallet": f"ton://transfer/{recipient_wallet}?{query}",
        "walt": "https://t.me/wallet",
    }


def to_jetton_units(amount: float, decimals: int) -> int:
    """Convert human-readable token amount to minimal units (nanotons / jetton units)."""
    return int(round(amount * (10**decimals)))


def calculate_gram_amount(price_usdt: float, token_price_usd: float) -> float:
    """Convert USD/USDT price to native TON amount (displayed as GRAM) rounded to 1 decimal place."""
    if token_price_usd <= 0:
        raise ValueError("Token price must be positive")
    return round(price_usdt / token_price_usd, 1)


def calculate_rub_amount(price_usdt: float, usd_rub_rate: float) -> int:
    """Convert USD/USDT price to RUB rounded to the nearest multiple of 10."""
    if usd_rub_rate <= 0:
        raise ValueError("USD/RUB rate must be positive")
    rounded = int(round((price_usdt * usd_rub_rate) / 10.0) * 10)
    return max(10, rounded) if price_usdt > 0 else 0


async def get_usd_rub_rate(tonapi_key: str = "") -> float:
    """Fetch current USD/USDT to RUB exchange rate with short in-memory cache."""
    now = time.monotonic()
    cached = _rate_cache.get("USD_RUB")
    if cached is not None and (now - cached[1]) < RATE_CACHE_TTL_SECONDS:
        return cached[0]

    client = _get_http_client()
    try:
        response = await client.get(
            f"{TONAPI_BASE_URL}/rates",
            params={"tokens": "usdt", "currencies": "rub"},
            headers=_build_headers(tonapi_key),
        )
        response.raise_for_status()
        rate = float(response.json()["rates"]["USDT"]["prices"]["RUB"])
    except Exception:
        fallback = await client.get("https://www.cbr-xml-daily.ru/daily_json.js")
        fallback.raise_for_status()
        rate = float(fallback.json()["Valute"]["USD"]["Value"])

    _rate_cache["USD_RUB"] = (rate, now)
    return rate


async def get_ton_price_usd(tonapi_key: str = "") -> float:
    """Fetch current native TON price in USD from TonAPI with a short in-memory cache."""
    now = time.monotonic()
    cached = _rate_cache.get("TON")
    if cached is not None and (now - cached[1]) < RATE_CACHE_TTL_SECONDS:
        return cached[0]

    client = _get_http_client()
    response = await client.get(
        f"{TONAPI_BASE_URL}/rates",
        params={"tokens": "ton", "currencies": "usd"},
        headers=_build_headers(tonapi_key),
    )
    response.raise_for_status()
    price = float(response.json()["rates"]["TON"]["prices"]["USD"])
    _rate_cache["TON"] = (price, now)
    return price


async def resolve_raw_address(address: str, tonapi_key: str = "") -> str:
    """Resolve friendly TON address (EQ/UQ) to raw format (0:...) via TonAPI."""
    if address.startswith("0:") or address.startswith("-1:"):
        return address.lower()
    if address in _raw_address_cache:
        return _raw_address_cache[address]

    client = _get_http_client()
    response = await client.get(
        f"{TONAPI_BASE_URL}/accounts/{address}",
        headers=_build_headers(tonapi_key),
    )
    response.raise_for_status()
    raw = str(response.json()["address"]).lower()
    _raw_address_cache[address] = raw
    return raw


def _find_matching_event_id(
    events: list[dict[str, Any]],
    action_type: str,
    recipient_raw: str,
    expected_units: int,
    memo_code: str,
    jetton_raw: str | None = None,
) -> str | None:
    """Scan TonAPI events for a confirmed transfer matching recipient, amount, memo, and optional jetton."""
    for event in events:
        if event.get("in_progress"):
            continue
        event_id = event.get("event_id")
        if not event_id:
            continue

        for action in event.get("actions", []):
            if action.get("type") != action_type or action.get("status") != "ok":
                continue

            transfer = action.get(action_type) or {}
            recipient_addr = str(transfer.get("recipient", {}).get("address", "")).lower()
            comment = str(transfer.get("comment") or "").strip()

            if jetton_raw is not None:
                jetton_addr = str(transfer.get("jetton", {}).get("address", "")).lower()
                if jetton_addr != jetton_raw:
                    continue

            try:
                amount = int(transfer.get("amount", 0))
            except (TypeError, ValueError):
                continue

            if (
                recipient_addr == recipient_raw
                and amount >= expected_units
                and comment == memo_code
            ):
                return str(event_id)
    return None


async def _fetch_account_events(recipient_raw: str, tonapi_key: str) -> list[dict[str, Any]]:
    client = _get_http_client()
    response = await client.get(
        f"{TONAPI_BASE_URL}/accounts/{recipient_raw}/events",
        params={"limit": EVENTS_FETCH_LIMIT},
        headers=_build_headers(tonapi_key),
    )
    response.raise_for_status()
    return response.json().get("events", [])


async def find_matching_jetton_payment(
    recipient_wallet: str,
    jetton_master: str,
    expected_units: int,
    memo_code: str,
    tonapi_key: str = "",
) -> str | None:
    """Check recent account events on TonAPI for a matching Jetton payment."""
    recipient_raw = await resolve_raw_address(recipient_wallet, tonapi_key)
    jetton_raw = await resolve_raw_address(jetton_master, tonapi_key)
    events = await _fetch_account_events(recipient_raw, tonapi_key)
    return _find_matching_event_id(
        events=events,
        action_type="JettonTransfer",
        recipient_raw=recipient_raw,
        expected_units=expected_units,
        memo_code=memo_code,
        jetton_raw=jetton_raw,
    )


async def find_matching_ton_payment(
    recipient_wallet: str,
    expected_units: int,
    memo_code: str,
    tonapi_key: str = "",
) -> str | None:
    """Check recent account events on TonAPI for a matching native TON payment."""
    recipient_raw = await resolve_raw_address(recipient_wallet, tonapi_key)
    events = await _fetch_account_events(recipient_raw, tonapi_key)
    return _find_matching_event_id(
        events=events,
        action_type="TonTransfer",
        recipient_raw=recipient_raw,
        expected_units=expected_units,
        memo_code=memo_code,
    )
