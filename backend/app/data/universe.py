"""Curated NSE liquid stock universe across 9 major Indian industries & Large/Mid/Small Cap."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class StockMeta:
    symbol: str          # NSE symbol (e.g. RELIANCE)
    name: str
    industry: str
    cap_category: str    # "Large Cap", "Mid Cap", "Small Cap"
    kite_exchange: str = "NSE"

    @property
    def yf_symbol(self) -> str:
        return f"{self.symbol}.NS"


MAJOR_INDUSTRIES: List[str] = [
    "Banking & Financial Services",
    "Information Technology",
    "Pharma & Healthcare",
    "Energy & Power",
    "Auto & EV",
    "FMCG & Consumer",
    "Capital Goods & Infra",
    "Metals & Materials",
    "Telecom & Digital",
]

# 60 high-liquidity, actively traded NSE stocks balanced across 9 industries and Large / Mid / Small Cap.
# Keeps initial scan fast (~15-25s live fetch, <50ms cached) while ensuring >=10 quality candidates per Cap bucket
# and solid multi-stock coverage in every major industry.
UNIVERSE: List[StockMeta] = [
    # --- Banking & Financial Services ---
    StockMeta("HDFCBANK", "HDFC Bank Ltd", "Banking & Financial Services", "Large Cap"),
    StockMeta("ICICIBANK", "ICICI Bank Ltd", "Banking & Financial Services", "Large Cap"),
    StockMeta("SBIN", "State Bank of India", "Banking & Financial Services", "Large Cap"),
    StockMeta("BAJFINANCE", "Bajaj Finance Ltd", "Banking & Financial Services", "Large Cap"),
    StockMeta("FEDERALBNK", "The Federal Bank Ltd", "Banking & Financial Services", "Mid Cap"),
    StockMeta("IDFCFIRSTB", "IDFC First Bank Ltd", "Banking & Financial Services", "Mid Cap"),
    StockMeta("BSE", "BSE Ltd", "Banking & Financial Services", "Mid Cap"),
    StockMeta("CDSL", "Central Depository Services (India)", "Banking & Financial Services", "Small Cap"),
    StockMeta("KARURVYSYA", "Karur Vysya Bank Ltd", "Banking & Financial Services", "Small Cap"),
    StockMeta("CREDITACC", "CreditAccess Grameen Ltd", "Banking & Financial Services", "Small Cap"),

    # --- Information Technology ---
    StockMeta("TCS", "Tata Consultancy Services Ltd", "Information Technology", "Large Cap"),
    StockMeta("INFY", "Infosys Ltd", "Information Technology", "Large Cap"),
    StockMeta("HCLTECH", "HCL Technologies Ltd", "Information Technology", "Large Cap"),
    StockMeta("PERSISTENT", "Persistent Systems Ltd", "Information Technology", "Mid Cap"),
    StockMeta("COFORGE", "Coforge Ltd", "Information Technology", "Mid Cap"),
    StockMeta("KPITTECH", "KPIT Technologies Ltd", "Information Technology", "Mid Cap"),
    StockMeta("BSOFT", "Birlasoft Ltd", "Information Technology", "Small Cap"),
    StockMeta("CYIENT", "Cyient Ltd", "Information Technology", "Small Cap"),
    StockMeta("ZENSARTECH", "Zensar Technologies Ltd", "Information Technology", "Small Cap"),

    # --- Pharma & Healthcare ---
    StockMeta("SUNPHARMA", "Sun Pharmaceutical Industries", "Pharma & Healthcare", "Large Cap"),
    StockMeta("CIPLA", "Cipla Ltd", "Pharma & Healthcare", "Large Cap"),
    StockMeta("DRREDDY", "Dr. Reddy's Laboratories Ltd", "Pharma & Healthcare", "Large Cap"),
    StockMeta("MAXHEALTH", "Max Healthcare Institute Ltd", "Pharma & Healthcare", "Mid Cap"),
    StockMeta("LUPIN", "Lupin Ltd", "Pharma & Healthcare", "Mid Cap"),
    StockMeta("AUROPHARMA", "Aurobindo Pharma Ltd", "Pharma & Healthcare", "Mid Cap"),
    StockMeta("NH", "Narayana Hrudayalaya Ltd", "Pharma & Healthcare", "Small Cap"),
    StockMeta("LALPATHLAB", "Dr. Lal PathLabs Ltd", "Pharma & Healthcare", "Small Cap"),
    StockMeta("METROPOLIS", "Metropolis Healthcare Ltd", "Pharma & Healthcare", "Small Cap"),
    StockMeta("NATCOPHARM", "Natco Pharma Ltd", "Pharma & Healthcare", "Small Cap"),

    # --- Energy & Power ---
    StockMeta("RELIANCE", "Reliance Industries Ltd", "Energy & Power", "Large Cap"),
    StockMeta("NTPC", "NTPC Ltd", "Energy & Power", "Large Cap"),
    StockMeta("POWERGRID", "Power Grid Corp of India", "Energy & Power", "Large Cap"),
    StockMeta("TATAPOWER", "Tata Power Company Ltd", "Energy & Power", "Mid Cap"),
    StockMeta("NHPC", "NHPC Ltd", "Energy & Power", "Mid Cap"),
    StockMeta("CESC", "CESC Ltd", "Energy & Power", "Small Cap"),
    StockMeta("INOXWIND", "Inox Wind Ltd", "Energy & Power", "Small Cap"),

    # --- Auto & EV ---
    StockMeta("M&M", "Mahindra & Mahindra Ltd", "Auto & EV", "Large Cap"),
    StockMeta("MARUTI", "Maruti Suzuki India Ltd", "Auto & EV", "Large Cap"),
    StockMeta("BAJAJ-AUTO", "Bajaj Auto Ltd", "Auto & EV", "Large Cap"),
    StockMeta("ASHOKLEY", "Ashok Leyland Ltd", "Auto & EV", "Mid Cap"),
    StockMeta("SONACOMS", "Sona BLW Precision Forgings", "Auto & EV", "Mid Cap"),
    StockMeta("EXIDEIND", "Exide Industries Ltd", "Auto & EV", "Mid Cap"),
    StockMeta("OLECTRA", "Olectra Greentech Ltd", "Auto & EV", "Small Cap"),
    StockMeta("GABRIEL", "Gabriel India Ltd", "Auto & EV", "Small Cap"),

    # --- FMCG & Consumer ---
    StockMeta("ITC", "ITC Ltd", "FMCG & Consumer", "Large Cap"),
    StockMeta("HINDUNILVR", "Hindustan Unilever Ltd", "FMCG & Consumer", "Large Cap"),
    StockMeta("TRENT", "Trent Ltd", "FMCG & Consumer", "Large Cap"),
    StockMeta("TITAN", "Titan Company Ltd", "FMCG & Consumer", "Large Cap"),
    StockMeta("COLPAL", "Colgate-Palmolive (India) Ltd", "FMCG & Consumer", "Mid Cap"),
    StockMeta("MARICO", "Marico Ltd", "FMCG & Consumer", "Mid Cap"),
    StockMeta("RADICO", "Radico Khaitan Ltd", "FMCG & Consumer", "Small Cap"),
    StockMeta("BIKAJI", "Bikaji Foods International", "FMCG & Consumer", "Small Cap"),

    # --- Capital Goods & Infra ---
    StockMeta("LT", "Larsen & Toubro Ltd", "Capital Goods & Infra", "Large Cap"),
    StockMeta("HAL", "Hindustan Aeronautics Ltd", "Capital Goods & Infra", "Large Cap"),
    StockMeta("BEL", "Bharat Electronics Ltd", "Capital Goods & Infra", "Large Cap"),
    StockMeta("CUMMINSIND", "Cummins India Ltd", "Capital Goods & Infra", "Mid Cap"),
    StockMeta("POLYCAB", "Polycab India Ltd", "Capital Goods & Infra", "Mid Cap"),
    StockMeta("DIXON", "Dixon Technologies (India)", "Capital Goods & Infra", "Mid Cap"),
    StockMeta("KEI", "KEI Industries Ltd", "Capital Goods & Infra", "Mid Cap"),
    StockMeta("KPIL", "Kalpataru Projects International", "Capital Goods & Infra", "Small Cap"),
    StockMeta("DATAPATTNS", "Data Patterns (India) Ltd", "Capital Goods & Infra", "Small Cap"),

    # --- Metals & Materials ---
    StockMeta("TATASTEEL", "Tata Steel Ltd", "Metals & Materials", "Large Cap"),
    StockMeta("HINDALCO", "Hindalco Industries Ltd", "Metals & Materials", "Large Cap"),
    StockMeta("JSWSTEEL", "JSW Steel Ltd", "Metals & Materials", "Large Cap"),
    StockMeta("APLAPOLLO", "APL Apollo Tubes Ltd", "Metals & Materials", "Mid Cap"),
    StockMeta("DEEPAKNTR", "Deepak Nitrite Ltd", "Metals & Materials", "Mid Cap"),
    StockMeta("NAVINFLUOR", "Navin Fluorine International", "Metals & Materials", "Small Cap"),
    StockMeta("GRAVITA", "Gravita India Ltd", "Metals & Materials", "Small Cap"),

    # --- Telecom & Digital ---
    StockMeta("BHARTIARTL", "Bharti Airtel Ltd", "Telecom & Digital", "Large Cap"),
    StockMeta("ETERNAL", "Eternal Ltd (Zomato)", "Telecom & Digital", "Large Cap"),
    StockMeta("INDUSINDBK", "IndusInd Bank Ltd", "Banking & Financial Services", "Mid Cap"),
    StockMeta("NAUKRI", "Info Edge (India) Ltd", "Telecom & Digital", "Mid Cap"),
    StockMeta("POLICYBZR", "PB Fintech Ltd", "Telecom & Digital", "Mid Cap"),
    StockMeta("TATACOMM", "Tata Communications Ltd", "Telecom & Digital", "Mid Cap"),
    StockMeta("INDIAMART", "IndiaMART InterMESH Ltd", "Telecom & Digital", "Small Cap"),
    StockMeta("TANLA", "Tanla Platforms Ltd", "Telecom & Digital", "Small Cap"),
]

UNIVERSE_BY_SYMBOL: Dict[str, StockMeta] = {s.symbol.upper(): s for s in UNIVERSE}


def lookup_stock_meta(symbol: str) -> StockMeta:
    clean = symbol.upper().replace(".NS", "").replace(".BO", "").strip()
    if clean in UNIVERSE_BY_SYMBOL:
        return UNIVERSE_BY_SYMBOL[clean]
    return StockMeta(
        symbol=clean,
        name=clean,
        industry="Diversified / Other",
        cap_category="Mid Cap",
    )


def infer_cap_category(market_cap_cr: float | None, fallback: str = "Mid Cap") -> str:
    """SEBI/AMFI-aligned Indian market cap buckets (in ₹ Crore)."""
    if market_cap_cr is None or market_cap_cr <= 0:
        return fallback
    if market_cap_cr >= 90000:
        return "Large Cap"
    if market_cap_cr >= 28000:
        return "Mid Cap"
    return "Small Cap"
