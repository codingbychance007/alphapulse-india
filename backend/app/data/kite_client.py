"""Zerodha Kite Connect v3 client (Equities, Live Quotes, Historical OHLCV, and Coin Mutual Funds)."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from app.config import CACHE_DIR, get_settings

logger = logging.getLogger(__name__)

SESSION_FILE = CACHE_DIR / "kite_session.json"
INSTRUMENTS_CACHE = CACHE_DIR / "kite_nse_instruments.json"
IST = timezone(timedelta(hours=5, minutes=30))


def _kite_trading_day_ist() -> str:
    """Zerodha Kite access tokens reset around 06:00 AM IST each day."""
    now_ist = datetime.now(IST)
    if now_ist.hour < 6:
        now_ist = now_ist - timedelta(days=1)
    return now_ist.strftime("%Y-%m-%d")


class KiteService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.api_key: str = self.settings.kite_api_key
        self.api_secret: str = self.settings.kite_api_secret
        self.access_token: str = self.settings.kite_access_token
        self.user_name: Optional[str] = None
        self.user_id: Optional[str] = None
        self._kite = None
        self._instruments_map: Dict[str, int] = {}
        self._load_persisted_session()
        self._init_client()

    def _load_persisted_session(self) -> None:
        if SESSION_FILE.exists():
            try:
                data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
                self.api_key = data.get("api_key") or self.api_key
                self.api_secret = data.get("api_secret") or self.api_secret
                # Load saved token and validate live via kc.profile() in _init_client()
                if data.get("access_token") and not self.access_token:
                    self.access_token = data.get("access_token", "")
                    self.user_name = data.get("user_name")
                    self.user_id = data.get("user_id")
            except Exception as exc:
                logger.warning("Failed to load persisted Kite session: %s", exc)

    def _persist_session(self) -> None:
        payload = {
            "api_key": self.api_key,
            "api_secret": self.api_secret,
            "access_token": self.access_token,
            "user_name": self.user_name,
            "user_id": self.user_id,
            "saved_date": _kite_trading_day_ist(),
        }
        SESSION_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        try:
            os.chmod(SESSION_FILE, 0o600)
        except OSError:
            pass

    def _init_client(self) -> None:
        if not self.api_key:
            self._kite = None
            return
        try:
            from kiteconnect import KiteConnect
            from kiteconnect.exceptions import TokenException, PermissionException

            kc = KiteConnect(api_key=self.api_key)
            if self.access_token:
                kc.set_access_token(self.access_token)
                try:
                    profile = kc.profile()
                    self.user_name = profile.get("user_name") or profile.get("user_shortname")
                    self.user_id = profile.get("user_id")
                except (TokenException, PermissionException) as exc:
                    logger.info("Kite access token expired/invalid: %s", exc)
                    self.access_token = ""
                except Exception as exc:
                    # Keep token on transient network errors so user isn't logged out unnecessarily
                    logger.warning("Transient error validating Kite profile: %s", exc)
            self._kite = kc
        except Exception as exc:
            logger.warning("KiteConnect init error: %s", exc)
            self._kite = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def is_connected(self) -> bool:
        return bool(self._kite and self.access_token)

    def get_login_url(self) -> Optional[str]:
        if not self._kite:
            return None
        try:
            return self._kite.login_url()
        except Exception:
            return None

    def configure(self, api_key: str, api_secret: str = "", access_token: str = "") -> Dict[str, Any]:
        self.api_key = api_key.strip()
        if api_secret:
            self.api_secret = api_secret.strip()
        if access_token:
            self.access_token = access_token.strip()
        self._init_client()
        self._persist_session()
        return self.status()

    def complete_login(self, request_token: str) -> Dict[str, Any]:
        if not self._kite or not self.api_secret:
            raise ValueError("Kite API Key and API Secret must be configured before completing OAuth.")
        session_data = self._kite.generate_session(request_token.strip(), api_secret=self.api_secret)
        self.access_token = session_data["access_token"]
        self.user_name = session_data.get("user_name") or session_data.get("user_shortname")
        self.user_id = session_data.get("user_id")
        self._kite.set_access_token(self.access_token)
        self._persist_session()
        return self.status()

    def disconnect(self) -> Dict[str, Any]:
        self.access_token = ""
        self.user_name = None
        self.user_id = None
        self._persist_session()
        self._init_client()
        return self.status()

    def status(self) -> Dict[str, Any]:
        masked = None
        if self.api_key:
            masked = self.api_key[:4] + "****" + self.api_key[-2:] if len(self.api_key) > 6 else "****"
        if self.is_connected:
            note = f"Connected to Zerodha Kite ({self.user_id or 'Active Session'}). Live quotes, Kite equity holdings & Coin MF holdings enabled."
        elif self.is_configured:
            note = "Kite API key configured. Complete daily Zerodha OAuth login to pull live Kite quotes & Coin holdings; Yahoo Finance live fallback is active."
        else:
            note = "Kite API not configured yet. Using live Yahoo Finance NSE market data & demo/CSV portfolio mode until connected."
        return {
            "configured": self.is_configured,
            "connected": self.is_connected,
            "user_name": self.user_name,
            "user_id": self.user_id,
            "api_key_masked": masked,
            "login_url": self.get_login_url(),
            "mode_note": note,
        }

    def get_live_quotes(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """Fetch live quotes from Kite Connect for NSE symbols. Returns {} if not connected or unavailable."""
        if not self.is_connected or not symbols:
            return {}
        results: Dict[str, Dict[str, Any]] = {}
        try:
            # Kite supports up to 500 instruments per quote() call
            chunk_size = 200
            for i in range(0, len(symbols), chunk_size):
                batch = [f"NSE:{s.upper()}" for s in symbols[i : i + chunk_size]]
                raw = self._kite.quote(batch)
                for key, payload in raw.items():
                    sym = key.split(":")[-1].upper()
                    ohlc = payload.get("ohlc", {}) or {}
                    ltp = float(payload.get("last_price") or 0.0)
                    prev_close = float(ohlc.get("close") or ltp or 1.0)
                    if ltp > 0:
                        results[sym] = {
                            "ltp": ltp,
                            "open": float(ohlc.get("open") or ltp),
                            "high": float(ohlc.get("high") or ltp),
                            "low": float(ohlc.get("low") or ltp),
                            "prev_close": prev_close,
                            "day_change_pct": ((ltp - prev_close) / prev_close) * 100.0 if prev_close else 0.0,
                            "volume": payload.get("volume", 0),
                            "timestamp": str(payload.get("last_trade_time") or payload.get("timestamp") or ""),
                            "source": "Zerodha Kite Live",
                        }
        except Exception as exc:
            logger.warning("Kite live quote fetch failed (falling back to Yahoo Finance): %s", exc)
        return results

    def _ensure_instruments(self) -> None:
        if self._instruments_map or not self.is_connected:
            return
        if INSTRUMENTS_CACHE.exists():
            mtime = datetime.fromtimestamp(INSTRUMENTS_CACHE.stat().st_mtime, tz=timezone.utc)
            if datetime.now(timezone.utc) - mtime < timedelta(hours=18):
                try:
                    self._instruments_map = json.loads(INSTRUMENTS_CACHE.read_text(encoding="utf-8"))
                    return
                except Exception:
                    pass
        try:
            instruments = self._kite.instruments("NSE")
            mapping = {}
            for row in instruments:
                if row.get("instrument_type") == "EQ" and row.get("tradingsymbol"):
                    mapping[row["tradingsymbol"].upper()] = int(row["instrument_token"])
            self._instruments_map = mapping
            INSTRUMENTS_CACHE.write_text(json.dumps(mapping), encoding="utf-8")
        except Exception as exc:
            logger.warning("Kite instruments load failed: %s", exc)

    def get_historical_ohlcv(self, symbol: str, days: int = 420) -> Optional[pd.DataFrame]:
        """Fetch daily historical candles from Kite Connect if connected & subscribed."""
        if not self.is_connected:
            return None
        try:
            self._ensure_instruments()
            token = self._instruments_map.get(symbol.upper())
            if not token:
                return None
            to_dt = datetime.now()
            from_dt = to_dt - timedelta(days=days)
            candles = self._kite.historical_data(token, from_dt, to_dt, "day")
            if not candles:
                return None
            df = pd.DataFrame(candles)
            df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
            df = df.set_index("date").rename(
                columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"}
            )
            return df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        except Exception as exc:
            logger.info("Kite historical_data unavailable for %s (%s); using yfinance fallback.", symbol, exc)
            return None

    def get_equity_holdings(self) -> Optional[List[Dict[str, Any]]]:
        if not self.is_connected:
            return None
        try:
            return list(self._kite.holdings() or [])
        except Exception as exc:
            if "TokenException" in type(exc).__name__ or "token" in str(exc).lower() or "api_key" in str(exc).lower():
                logger.info("Kite session token expired during holdings fetch: %s", exc)
                self.access_token = ""
                self._persist_session()
            else:
                logger.warning("Failed to fetch Kite equity holdings: %s", exc)
            return None

    def get_coin_mf_holdings(self) -> Optional[List[Dict[str, Any]]]:
        if not self.is_connected:
            return None
        try:
            return list(self._kite.mf_holdings() or [])
        except Exception as exc:
            if "TokenException" in type(exc).__name__ or "token" in str(exc).lower():
                logger.info("Kite session token expired during Coin MF fetch: %s", exc)
                self.access_token = ""
                self._persist_session()
            else:
                logger.warning("Failed to fetch Zerodha Coin MF holdings: %s", exc)
            return None


kite_service = KiteService()
