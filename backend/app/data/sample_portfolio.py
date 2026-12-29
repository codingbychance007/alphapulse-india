"""Sample Zerodha Kite + Coin portfolio & Zerodha CSV parser for instant prototyping before/alongside live OAuth."""

from __future__ import annotations

import csv
import io
import logging
import re
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

# Realistic sample Zerodha Kite equity holdings (used only when Kite isn't connected & no CSV uploaded)
DEMO_KITE_EQUITIES: List[Dict[str, Any]] = [
    {"tradingsymbol": "HDFCBANK", "quantity": 45, "average_price": 1540.0, "holding_days": 420},
    {"tradingsymbol": "TCS", "quantity": 18, "average_price": 3890.0, "holding_days": 395},
    {"tradingsymbol": "INFY", "quantity": 35, "average_price": 1620.0, "holding_days": 210},
    {"tradingsymbol": "RELIANCE", "quantity": 40, "average_price": 1340.0, "holding_days": 510},
    {"tradingsymbol": "INDUSINDBK", "quantity": 55, "average_price": 1380.0, "holding_days": 280},
    {"tradingsymbol": "HAL", "quantity": 15, "average_price": 3950.0, "holding_days": 310},
    {"tradingsymbol": "SUNPHARMA", "quantity": 30, "average_price": 1520.0, "holding_days": 480},
    {"tradingsymbol": "TATASTEEL", "quantity": 300, "average_price": 162.0, "holding_days": 150},
    {"tradingsymbol": "PERSISTENT", "quantity": 12, "average_price": 4600.0, "holding_days": 250},
    {"tradingsymbol": "BSOFT", "quantity": 110, "average_price": 680.0, "holding_days": 190},
]

# Realistic sample Zerodha Coin Mutual Fund holdings with AMFI scheme codes for live NAV lookup via api.mfapi.in
DEMO_COIN_MUTUAL_FUNDS: List[Dict[str, Any]] = [
    {
        "tradingsymbol": "INF879O01027",
        "amfi_code": "122639",
        "fund": "Parag Parikh Flexi Cap Fund - Direct Plan - Growth",
        "category": "Flexi Cap Equity",
        "cap_category": "Large & Mid Cap",
        "quantity": 1850.5,
        "average_price": 68.40,
        "fallback_nav": 88.20,
        "expense_ratio": 0.62,
        "holding_days": 540,
    },
    {
        "tradingsymbol": "INF204K01K15",
        "amfi_code": "118778",
        "fund": "Nippon India Small Cap Fund - Direct Plan - Growth",
        "category": "Small Cap Equity",
        "cap_category": "Small Cap",
        "quantity": 720.0,
        "average_price": 148.0,
        "fallback_nav": 182.5,
        "expense_ratio": 0.68,
        "holding_days": 410,
    },
    {
        "tradingsymbol": "INF179K01XQ0",
        "amfi_code": "118989",
        "fund": "HDFC Mid-Cap Opportunities Fund - Direct Plan - Growth",
        "category": "Mid Cap Equity",
        "cap_category": "Mid Cap",
        "quantity": 640.0,
        "average_price": 162.0,
        "fallback_nav": 198.4,
        "expense_ratio": 0.76,
        "holding_days": 380,
    },
    {
        "tradingsymbol": "INF846K01EW2",
        "amfi_code": "120503",
        "fund": "Axis Bluechip Fund - Direct Plan - Growth",
        "category": "Large Cap Equity",
        "cap_category": "Large Cap",
        "quantity": 1400.0,
        "average_price": 56.8,
        "fallback_nav": 61.2,
        "expense_ratio": 0.66,
        "holding_days": 620,
    },
    {
        "tradingsymbol": "INF109K01Z48",
        "amfi_code": "120586",
        "fund": "ICICI Prudential Nifty 50 Index Fund - Direct Plan - Growth",
        "category": "Index Large Cap",
        "cap_category": "Large Cap",
        "quantity": 450.0,
        "average_price": 235.0,
        "fallback_nav": 266.0,
        "expense_ratio": 0.17,
        "holding_days": 490,
    },
]

_MF_NAV_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_MF_SEARCH_CACHE: Dict[str, Optional[str]] = {}
MF_CACHE_TTL_SECONDS = 3600


def _resolve_amfi_code_by_name(fund_name: str) -> Optional[str]:
    """Resolve an AMFI scheme code for a Zerodha Coin mutual fund name via api.mfapi.in/mf/search."""
    clean = re.sub(r"\s*-\s*(direct|regular|growth|plan|idcw|option).*", "", fund_name, flags=re.I).strip()
    if not clean or len(clean) < 5:
        return None
    cache_key = clean.lower()
    if cache_key in _MF_SEARCH_CACHE:
        return _MF_SEARCH_CACHE[cache_key]
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(f"https://api.mfapi.in/mf/search?q={urllib.parse.quote(clean)}")
            if resp.status_code == 200:
                matches = resp.json() or []
                # Prefer Direct Plan Growth match (Coin exclusively offers Direct plans)
                best = None
                for m in matches:
                    sname = str(m.get("schemeName") or "").lower()
                    if "direct" in sname and "growth" in sname:
                        best = str(m.get("schemeCode"))
                        break
                if best is None and matches:
                    best = str(matches[0].get("schemeCode"))
                _MF_SEARCH_CACHE[cache_key] = best
                return best
    except Exception as exc:
        logger.debug("AMFI search failed for %s: %s", clean, exc)
    _MF_SEARCH_CACHE[cache_key] = None
    return None


def fetch_mf_live_stats(
    amfi_code: Optional[str],
    fallback_nav: float,
    fund_name: str = "",
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Fetch live AMFI mutual fund NAV & 3M/1Y trailing returns via api.mfapi.in with TTL & name lookup."""
    code = amfi_code or (_resolve_amfi_code_by_name(fund_name) if fund_name else None)
    if not code:
        return {"nav": fallback_nav, "ret_3m": None, "ret_1y": None, "source": "Kite/CSV NAV (AMFI unmatched)"}
    now = time.time()
    if not force_refresh and code in _MF_NAV_CACHE:
        ts, cached = _MF_NAV_CACHE[code]
        if now - ts <= MF_CACHE_TTL_SECONDS:
            return cached
    try:
        with httpx.Client(timeout=6.0) as client:
            resp = client.get(f"https://api.mfapi.in/mf/{code}")
            if resp.status_code == 200:
                payload = resp.json()
                data = payload.get("data") or []
                if data:
                    latest_nav = float(data[0]["nav"])
                    nav_3m = float(data[min(63, len(data) - 1)]["nav"])
                    nav_1y = float(data[min(250, len(data) - 1)]["nav"])
                    res = {
                        "nav": round(latest_nav, 2),
                        "ret_3m": round(((latest_nav - nav_3m) / nav_3m) * 100.0, 2) if nav_3m else 0.0,
                        "ret_1y": round(((latest_nav - nav_1y) / nav_1y) * 100.0, 2) if nav_1y else 0.0,
                        "nav_date": data[0].get("date", ""),
                        "source": "AMFI Live NAV",
                    }
                    _MF_NAV_CACHE[code] = (now, res)
                    return res
    except Exception as exc:
        logger.debug("AMFI NAV fetch failed for %s: %s", code, exc)
    return {"nav": fallback_nav, "ret_3m": None, "ret_1y": None, "source": "Fallback NAV"}


def _parse_float(raw: Any) -> float:
    if raw is None:
        return 0.0
    cleaned = str(raw).replace(",", "").replace("₹", "").strip()
    return float(cleaned) if cleaned else 0.0


def parse_zerodha_holdings_csv(csv_text: str) -> Dict[str, List[Dict[str, Any]]]:
    """Parse exported Zerodha Kite / Console holdings CSV into equity & MF rows."""
    equities: List[Dict[str, Any]] = []
    mfs: List[Dict[str, Any]] = []

    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    for row in reader:
        norm = {k.strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        sym = (
            norm.get("instrument")
            or norm.get("symbol")
            or norm.get("tradingsymbol")
            or norm.get("fund")
            or ""
        ).strip()
        if not sym:
            continue
        try:
            qty = _parse_float(norm.get("qty.") or norm.get("qty") or norm.get("quantity") or norm.get("units") or 0)
            avg = _parse_float(norm.get("avg. cost") or norm.get("avg cost") or norm.get("average_price") or norm.get("avg price") or 0)
            ltp = _parse_float(norm.get("ltp") or norm.get("last_price") or norm.get("nav") or 0)
        except ValueError:
            continue
        if qty <= 0:
            continue

        is_mf = (
            "fund" in sym.lower()
            or "direct" in sym.lower()
            or "growth" in sym.lower()
            or norm.get("type", "").lower() in ("mf", "mutual_fund", "coin")
        )
        if is_mf:
            mfs.append(
                {
                    "tradingsymbol": sym[:18].upper().replace(" ", "_"),
                    "fund": sym,
                    "category": norm.get("category") or "Flexi Cap Equity",
                    "cap_category": "Flexi / Multi Cap",
                    "quantity": qty,
                    "average_price": avg if avg > 0 else ltp,
                    "last_price": ltp if ltp > 0 else avg,
                    "fallback_nav": ltp if ltp > 0 else avg,
                }
            )
        else:
            equities.append(
                {
                    "tradingsymbol": sym.upper().replace(".NS", "").replace("-EQ", ""),
                    "quantity": qty,
                    "average_price": avg if avg > 0 else ltp,
                    "last_price": ltp,
                }
            )

    return {"equities": equities, "mutual_funds": mfs}
