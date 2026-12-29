"""Fundamental analysis & financial health scoring tailored to Indian equities."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.models.schemas import FundamentalMetrics


# Sector-aware reference PE medians for Indian NSE markets
SECTOR_FAIR_PE: Dict[str, float] = {
    "Banking & Financial Services": 19.0,
    "Information Technology": 28.0,
    "Pharma & Healthcare": 32.0,
    "Energy & Power": 18.0,
    "Auto & EV": 26.0,
    "FMCG & Consumer": 45.0,
    "Capital Goods & Infra": 38.0,
    "Metals & Materials": 20.0,
    "Telecom & Digital": 45.0,
}


def analyze_fundamentals(raw: Optional[Dict[str, Any]], industry: str) -> FundamentalMetrics:
    data = raw or {}
    pe = data.get("pe_ratio")
    fpe = data.get("forward_pe")
    pb = data.get("pb_ratio")
    roe = data.get("roe_pct")
    roa = data.get("roa_pct")
    de = data.get("debt_to_equity")
    rev_g = data.get("revenue_growth_pct")
    earn_g = data.get("earnings_growth_pct")
    opm = data.get("operating_margin_pct")
    div_y = data.get("dividend_yield_pct")
    fcf = data.get("free_cash_flow_cr")
    insider = data.get("promoter_or_insider_pct")
    beta = data.get("beta")
    mcap_cr = data.get("market_cap_cr")

    is_financial = "Banking" in industry or "Financial" in industry
    fair_pe = SECTOR_FAIR_PE.get(industry, 26.0)

    highlights: List[str] = []
    red_flags: List[str] = []

    # 1. Valuation Score (0-25)
    val_score = 12.5
    effective_pe = fpe if (fpe is not None and fpe > 0) else pe
    valuation_label = "Fair"
    if effective_pe is not None and effective_pe > 0:
        ratio = effective_pe / fair_pe
        if ratio <= 0.78:
            val_score = 23.0
            valuation_label = "Attractive"
            highlights.append(f"Attractive valuation at {effective_pe:.1f}x PE vs sector norm ~{fair_pe:.0f}x.")
        elif ratio <= 1.05:
            val_score = 18.5
            valuation_label = "Reasonable"
        elif ratio <= 1.35:
            val_score = 13.0
            valuation_label = "Fair / Slightly Rich"
        elif ratio <= 1.8:
            val_score = 8.0
            valuation_label = "Expensive"
            red_flags.append(f"Rich valuation ({effective_pe:.1f}x PE vs sector norm ~{fair_pe:.0f}x) limits margin of safety.")
        else:
            val_score = 4.0
            valuation_label = "Stretched"
            red_flags.append(f"Stretched valuation at {effective_pe:.1f}x PE; high multiple-compression risk.")
    elif effective_pe is not None and effective_pe <= 0:
        val_score = 4.0
        valuation_label = "Loss-Making"
        red_flags.append("Negative trailing earnings (loss-making).")

    if fpe is not None and pe is not None and fpe > 0 and pe > 0 and fpe < pe * 0.88:
        val_score = min(25.0, val_score + 2.0)
        highlights.append(f"Forward PE ({fpe:.1f}x) shows healthy earnings expansion vs trailing PE ({pe:.1f}x).")
    elif fpe is not None and fpe <= 0:
        val_score = max(0.0, val_score - 3.0)
        red_flags.append(f"Negative forward earnings estimate (Forward PE {fpe:.1f}x).")

    # 2. Profitability & Capital Efficiency (0-30)
    prof_score = 14.0
    if roe is not None:
        if roe >= 20:
            prof_score = 24.0
            highlights.append(f"High capital efficiency with ROE of {roe:.1f}%.")
        elif roe >= 14:
            prof_score = 19.0
            highlights.append(f"Solid ROE of {roe:.1f}%.")
        elif roe >= 9:
            prof_score = 13.0
        else:
            prof_score = 6.0
            red_flags.append(f"Sub-par ROE ({roe:.1f}%), trailing cost of equity.")

    if opm is not None:
        if opm >= 20:
            prof_score = min(30.0, prof_score + 5.0)
            highlights.append(f"Strong operating margin at {opm:.1f}%.")
        elif opm >= 12:
            prof_score = min(30.0, prof_score + 2.5)
        elif opm < 5 and not is_financial:
            prof_score = max(0.0, prof_score - 4.0)
            red_flags.append(f"Thin operating margin ({opm:.1f}%).")

    # 3. Growth Momentum (0-25)
    growth_score = 12.0
    if rev_g is not None:
        if rev_g >= 18:
            growth_score += 7.0
            highlights.append(f"Strong top-line expansion ({rev_g:+.1f}% YoY revenue growth).")
        elif rev_g >= 10:
            growth_score += 4.0
        elif rev_g < 2:
            growth_score -= 4.5
            red_flags.append(f"Sluggish revenue growth ({rev_g:+.1f}% YoY).")
    if earn_g is not None:
        if earn_g >= 20:
            growth_score += 6.0
            highlights.append(f"Robust earnings growth ({earn_g:+.1f}% YoY).")
        elif earn_g >= 10:
            growth_score += 3.5
        elif earn_g < -5:
            growth_score -= 5.5
            red_flags.append(f"Earnings contraction ({earn_g:+.1f}% YoY).")
    growth_score = max(0.0, min(25.0, growth_score))

    # 4. Balance Sheet & Cash Flow Quality (0-20)
    bs_score = 12.0
    if not is_financial and de is not None:
        if de < 0:
            bs_score -= 7.0
            red_flags.append(f"Negative shareholders' equity (D/E {de:.2f}x) — severe balance-sheet stress.")
        elif de <= 0.35:
            bs_score += 4.5
            highlights.append(f"Fortress low-debt balance sheet (D/E {de:.2f}x).")
        elif de <= 0.85:
            bs_score += 1.5
        elif de > 1.5:
            bs_score -= 6.0
            red_flags.append(f"Elevated leverage (Debt/Equity {de:.2f}x).")
    if fcf is not None:
        if fcf > 0:
            bs_score += 2.5
        elif fcf < 0 and not is_financial:
            bs_score -= 2.5
            red_flags.append("Negative trailing free cash flow (heavy capex or working capital drag).")
    if insider is not None and insider >= 40:
        bs_score += 1.0
    bs_score = max(0.0, min(20.0, bs_score))

    total = round(max(5.0, min(98.0, val_score + prof_score + growth_score + bs_score)), 1)

    return FundamentalMetrics(
        market_cap_cr=mcap_cr,
        pe_ratio=pe,
        forward_pe=fpe,
        pb_ratio=pb,
        roe_pct=roe,
        roa_pct=roa,
        debt_to_equity=de,
        revenue_growth_pct=rev_g,
        earnings_growth_pct=earn_g,
        operating_margin_pct=opm,
        dividend_yield_pct=div_y,
        free_cash_flow_cr=fcf,
        promoter_or_insider_pct=insider,
        beta=beta,
        fundamental_score=total,
        valuation_label=valuation_label,
        highlights=highlights[:4],
        red_flags=red_flags[:4],
    )
