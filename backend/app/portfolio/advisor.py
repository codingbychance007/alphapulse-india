"""Portfolio Advisor for Zerodha Kite (Equities) & Coin (Mutual Funds): Hold/Accumulate/Trim/Sell + Shifting Engine."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.agents.orchestrator import verify_portfolio_recommendations
from app.analytics.screener import evaluate_single_stock, screener_service
from app.data.kite_client import kite_service
from app.data.macro_news import macro_news_service
from app.data.market_data import compute_freshness, market_data_service
from app.data.sample_portfolio import (
    DEMO_COIN_MUTUAL_FUNDS,
    DEMO_KITE_EQUITIES,
    fetch_mf_live_stats,
    parse_zerodha_holdings_csv,
)
from app.data.universe import lookup_stock_meta
from app.models.schemas import (
    PortfolioAnalysisResponse,
    PortfolioHoldingRecommendation,
    PortfolioSummary,
    ShiftSuggestion,
)


# Curated low-cost Direct Coin Mutual Fund benchmarks for MF -> MF shifts (never shift safe MF capital into single stocks!)
RECOMMENDED_COIN_MFS: List[Dict[str, Any]] = [
    {
        "symbol": "UTI_NIFTY50_DIR",
        "name": "UTI Nifty 50 Index Fund - Direct Plan - Growth",
        "category": "Index Large Cap",
        "cap_category": "Large Cap",
        "expense_ratio": 0.17,
        "quality_score": 80.0,
        "note": "Ultra-low-cost (0.17% TER) broad NIFTY 50 exposure — replaces underperforming active Large Cap funds without adding single-stock risk.",
    },
    {
        "symbol": "PPFAS_FLEXI_DIR",
        "name": "Parag Parikh Flexi Cap Fund - Direct Plan - Growth",
        "category": "Flexi Cap Equity",
        "cap_category": "Large & Mid Cap",
        "expense_ratio": 0.62,
        "quality_score": 84.0,
        "note": "Diversified value-oriented Flexi Cap core with downside protection & global tech sleeve.",
    },
    {
        "symbol": "NIFTY_NEXT50_DIR",
        "name": "ICICI Prudential Nifty Next 50 Index Fund - Direct Plan - Growth",
        "category": "Index Large & Mid",
        "cap_category": "Large & Mid Cap",
        "expense_ratio": 0.30,
        "quality_score": 76.0,
        "note": "Low-cost diversified growth exposure to India's #51–100 emerging bluechips without high active fees.",
    },
    {
        "symbol": "MOTILAL_MID150_DIR",
        "name": "Motilal Oswal Nifty Midcap 150 Index Fund - Direct Plan - Growth",
        "category": "Index Mid Cap",
        "cap_category": "Mid Cap",
        "expense_ratio": 0.30,
        "quality_score": 78.0,
        "note": "Broad 150-stock mid-cap diversification at 0.30% TER, avoiding single-manager style drift.",
    },
    {
        "symbol": "HDFC_SHORT_DEBT_DIR",
        "name": "HDFC Short Term Debt Fund - Direct Plan - Growth",
        "category": "Debt / Fixed Income",
        "cap_category": "Debt / Safety",
        "expense_ratio": 0.30,
        "quality_score": 74.0,
        "note": "High-grade AAA/sovereign debt cushion to stabilize portfolio volatility.",
    },
]


class PortfolioAdvisorService:
    def __init__(self) -> None:
        self._uploaded_csv_portfolio: Optional[Dict[str, List[Dict[str, Any]]]] = None

    def load_csv_portfolio(self, csv_text: str) -> Dict[str, int]:
        parsed = parse_zerodha_holdings_csv(csv_text)
        if not parsed["equities"] and not parsed["mutual_funds"]:
            raise ValueError("No valid equity or mutual fund rows found in CSV.")
        self._uploaded_csv_portfolio = parsed
        return {
            "equities_loaded": len(parsed["equities"]),
            "mutual_funds_loaded": len(parsed["mutual_funds"]),
        }

    def clear_csv_portfolio(self) -> None:
        self._uploaded_csv_portfolio = None

    def analyze_portfolio(
        self, horizon_months: int = 9, force_refresh: bool = False
    ) -> PortfolioAnalysisResponse:
        # 1. Select portfolio source: Live Kite+Coin > Uploaded CSV > Demo Portfolio
        raw_equities: List[Dict[str, Any]] = []
        raw_mfs: List[Dict[str, Any]] = []
        data_mode = "DEMO_PORTFOLIO"

        if kite_service.is_connected:
            eq = kite_service.get_equity_holdings()
            mf = kite_service.get_coin_mf_holdings()
            if eq is not None or mf is not None:
                raw_equities = eq or []
                raw_mfs = mf or []
                data_mode = "LIVE_KITE_COIN"

        if data_mode != "LIVE_KITE_COIN" and self._uploaded_csv_portfolio is not None:
            raw_equities = self._uploaded_csv_portfolio["equities"]
            raw_mfs = self._uploaded_csv_portfolio["mutual_funds"]
            data_mode = "CSV_UPLOAD"

        if data_mode == "DEMO_PORTFOLIO":
            raw_equities = DEMO_KITE_EQUITIES
            raw_mfs = DEMO_COIN_MUTUAL_FUNDS

        # 2. Ensure screener top picks & macro context are available for shifting suggestions
        screener_res = screener_service.run_screen(horizon_months=horizon_months, force_refresh=force_refresh)
        macro = screener_res.macro
        top_candidates = list(screener_res.top_10_overall)
        for cap_list in screener_res.top_10_by_cap.values():
            for c in cap_list:
                if c.symbol not in {x.symbol for x in top_candidates}:
                    top_candidates.append(c)
        top_candidates.sort(key=lambda c: c.composite_score, reverse=True)

        # 3. Fetch live market data & fundamentals for all held equity symbols (incl. T+1 & pledged shares)
        def _total_eq_qty(row: Dict[str, Any]) -> float:
            return (
                float(row.get("quantity", 0) or 0)
                + float(row.get("t1_quantity", 0) or 0)
                + float(row.get("collateral_quantity", 0) or 0)
            )

        eq_symbols = [
            str(h.get("tradingsymbol", "")).upper().replace("-EQ", "").strip()
            for h in raw_equities
            if h.get("tradingsymbol") and _total_eq_qty(h) > 0
        ]
        ohlcv_map = market_data_service.fetch_batch_ohlcv(eq_symbols, force_refresh=force_refresh, period="18mo")
        fund_map = market_data_service.fetch_fundamentals(eq_symbols, force_refresh=force_refresh)

        oldest_ts = time.time()
        eq_evals: List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], float]] = []

        total_eq_val = 0.0
        total_eq_inv = 0.0
        for h in raw_equities:
            qty = _total_eq_qty(h)
            if qty <= 0:
                continue
            sym = str(h.get("tradingsymbol", "")).upper().replace("-EQ", "").strip()
            avg_price = float(h.get("average_price", 0) or 0)
            entry = ohlcv_map.get(sym)
            eval_data = None
            ltp = float(h.get("last_price", 0) or avg_price)
            if entry is not None:
                oldest_ts = min(oldest_ts, entry[0])
                f_raw = fund_map[sym][1] if sym in fund_map else None
                eval_data = evaluate_single_stock(
                    symbol=sym,
                    ohlcv_entry=entry,
                    fund_raw=f_raw,
                    macro=macro,
                    horizon_months=horizon_months,
                    fetch_news=False,
                    include_forecast_series=False,
                )
                ltp = eval_data["card"].ltp

            curr_val = qty * ltp
            inv_val = qty * (avg_price if avg_price > 0 else ltp)
            total_eq_val += curr_val
            total_eq_inv += inv_val
            eq_evals.append((h, eval_data, ltp))

        # 4. Evaluate Coin Mutual Fund holdings with live AMFI NAVs when available
        nifty_ind = next((i for i in macro.indicators if i.symbol == "^NSEI"), None)
        nifty_3m = 0.0
        if macro.sector_trends:
            s0 = macro.sector_trends[0]
            nifty_3m = s0.return_3m_pct - s0.relative_strength_vs_nifty

        mf_rows: List[Tuple[Dict[str, Any], Dict[str, Any], float]] = []
        total_mf_val = 0.0
        total_mf_inv = 0.0
        for m in raw_mfs:
            qty = float(m.get("quantity", 0) or 0)
            if qty <= 0:
                continue
            avg_nav = float(m.get("average_price", 0) or 0)
            fallback_nav = float(m.get("last_price") or m.get("fallback_nav") or avg_nav or 10.0)
            fund_name = str(m.get("fund") or m.get("tradingsymbol") or "")
            stats = fetch_mf_live_stats(
                m.get("amfi_code"),
                fallback_nav,
                fund_name=fund_name,
                force_refresh=force_refresh,
            )
            nav = float(m.get("last_price") or 0) if data_mode == "LIVE_KITE_COIN" and float(m.get("last_price") or 0) > 0 else float(stats["nav"])
            curr_val = qty * nav
            inv_val = qty * (avg_nav if avg_nav > 0 else nav)
            total_mf_val += curr_val
            total_mf_inv += inv_val
            mf_rows.append((m, stats, nav))

        actual_total_val = total_eq_val + total_mf_val
        actual_total_inv = total_eq_inv + total_mf_inv
        grand_total_val = max(actual_total_val, 1.0)
        grand_total_inv = max(actual_total_inv, 1.0)

        # 5. Build Equity Holding Recommendations
        equity_recs: List[PortfolioHoldingRecommendation] = []
        sector_vals: Dict[str, float] = {}
        cap_vals: Dict[str, float] = {}

        for h, eval_data, ltp in eq_evals:
            qty = _total_eq_qty(h)
            sym = str(h.get("tradingsymbol", "")).upper().replace("-EQ", "").strip()
            avg_price = float(h.get("average_price", 0) or ltp)
            inv_val = qty * avg_price
            curr_val = qty * ltp
            pnl_abs = curr_val - inv_val
            pnl_pct = ((ltp - avg_price) / avg_price) * 100.0 if avg_price > 0 else 0.0
            weight_pct = (curr_val / grand_total_val) * 100.0
            holding_days = h.get("holding_days")

            meta = lookup_stock_meta(sym)
            if eval_data:
                card = eval_data["card"]
                fund = eval_data["fundamentals"]
                tech = eval_data["technicals"]
                fc = eval_data["forecast"]
                targets = eval_data["targets"]
                score = card.composite_score
                name = card.name
                ind = card.industry
                cap_cat = card.cap_category
                conf_score = targets.confidence_score
                conf_tier = targets.confidence_tier
                t_low, t_high = targets.target_low, targets.target_high
                sl_low, sl_high = targets.stop_loss_structural, targets.stop_loss_tight
            else:
                score = 52.0
                name = meta.name
                ind = meta.industry
                cap_cat = meta.cap_category
                conf_score = 50.0
                conf_tier = "Low"
                t_low = round(ltp * 1.05, 2)
                t_high = round(ltp * 1.18, 2)
                sl_low = round(ltp * 0.88, 2)
                sl_high = round(ltp * 0.93, 2)
                fund = tech = fc = targets = None

            sector_vals[ind] = sector_vals.get(ind, 0.0) + curr_val
            cap_vals[cap_cat] = cap_vals.get(cap_cat, 0.0) + curr_val

            reasoning: List[str] = []
            risk_flags: List[str] = []

            # Action rules combining forward score, technical health, forecast & portfolio sizing
            if score >= 68 and weight_pct < 12.0:
                action = "ACCUMULATE"
                reasoning.append(f"High forward conviction ({score:.1f}/100) with modest portfolio weight ({weight_pct:.1f}%).")
            elif score >= 55 and weight_pct <= 16.0:
                action = "HOLD"
                reasoning.append(f"Solid risk-adjusted setup ({score:.1f}/100); continue riding positional trend.")
            elif weight_pct > 16.0 and score >= 52:
                action = "TRIM"
                reasoning.append(f"Single-stock weight ({weight_pct:.1f}%) exceeds prudent 16% concentration cap; trim 25–30% to lock gains.")
                risk_flags.append(f"Concentration risk: {weight_pct:.1f}% of total portfolio.")
            elif score >= 44:
                action = "TRIM"
                reasoning.append(f"Mediocre forward score ({score:.1f}/100); trim 35–50% and redeploy into higher-conviction leaders.")
            else:
                action = "SELL"
                reasoning.append(f"Weak forward score ({score:.1f}/100) driven by deteriorating technicals or weak fundamentals.")

            if eval_data and tech and fc and fund:
                reasoning.append(
                    f"Technicals: {tech.trend_regime} (RSI {tech.rsi_14 or 'N/A'}); ETS+ARIMA {horizon_months}M projection {fc.expected_return_pct:+.1f}%."
                )
                if fund.highlights:
                    reasoning.append(fund.highlights[0])
                if fund.red_flags:
                    risk_flags.extend(fund.red_flags[:2])
                if tech.dma_200 and ltp < tech.dma_200:
                    risk_flags.append(f"Trading below 200DMA (₹{tech.dma_200:,.2f}) — structural weakness.")
                    if action == "HOLD" and score < 58:
                        action = "TRIM"
                        reasoning[0] = f"Downgraded to TRIM ({score:.1f}/100): price breached below 200DMA (₹{tech.dma_200:,.2f})."

            if holding_days is None:
                tax_note = "Check Console holding period before selling (STCG 20% < 12M; LTCG 12.5% > 12M above ₹1.25L)"
            elif int(holding_days) >= 365:
                tax_note = "LTCG eligible (>12M, 12.5% above ₹1.25L exemption)"
            else:
                tax_note = f"STCG window (~{int(holding_days)}d held; 20% short-term tax if sold before 365d)"

            equity_recs.append(
                PortfolioHoldingRecommendation(
                    instrument_type="EQUITY",
                    source_platform="Kite",
                    symbol=sym,
                    name=name,
                    industry_or_category=ind,
                    cap_category=cap_cat,
                    quantity=round(qty, 2),
                    avg_price=round(avg_price, 2),
                    ltp=round(ltp, 2),
                    invested_value=round(inv_val, 2),
                    current_value=round(curr_val, 2),
                    pnl_abs=round(pnl_abs, 2),
                    pnl_pct=round(pnl_pct, 2),
                    weight_pct=round(weight_pct, 2),
                    composite_score=score,
                    action=action,
                    confidence_score=conf_score,
                    confidence_tier=conf_tier,
                    target_low=t_low,
                    target_high=t_high,
                    stop_loss_low=sl_low,
                    stop_loss_high=sl_high,
                    reasoning=reasoning[:3],
                    risk_flags=risk_flags[:3],
                    tax_note=tax_note,
                )
            )

        # 6. Build Coin Mutual Fund Recommendations
        mf_recs: List[PortfolioHoldingRecommendation] = []
        direct_large_cap_pct = (cap_vals.get("Large Cap", 0.0) / grand_total_val) * 100.0

        for m, stats, nav in mf_rows:
            qty = float(m.get("quantity", 0) or 0)
            avg_nav = float(m.get("average_price", 0) or nav)
            inv_val = qty * avg_nav
            curr_val = qty * nav
            pnl_abs = curr_val - inv_val
            pnl_pct = ((nav - avg_nav) / avg_nav) * 100.0 if avg_nav > 0 else 0.0
            weight_pct = (curr_val / grand_total_val) * 100.0
            fund_name = str(m.get("fund") or m.get("tradingsymbol") or "Coin Mutual Fund")
            sym = str(m.get("tradingsymbol") or fund_name[:12]).upper()
            category = str(m.get("category") or self._infer_mf_category(fund_name))
            cap_cat = str(m.get("cap_category") or self._infer_mf_cap(fund_name))
            expense = float(m.get("expense_ratio") or (0.20 if "index" in fund_name.lower() else 0.72))
            ret_3m = stats.get("ret_3m")
            ret_1y = stats.get("ret_1y")
            holding_days = m.get("holding_days")
            is_debt = "debt" in category.lower() or "fixed" in category.lower() or "liquid" in fund_name.lower()

            cap_vals[cap_cat] = cap_vals.get(cap_cat, 0.0) + curr_val

            reasoning: List[str] = []
            risk_flags: List[str] = []

            if is_debt:
                # Score Debt/Liquid funds on stability & low expense rather than NIFTY 50 equity alpha
                eff_1y = float(ret_1y) if ret_1y is not None else 7.0
                score = 68.0 + np.clip((eff_1y - 6.5) * 3.0, -10.0, 12.0) - max(0.0, (expense - 0.45) * 15.0)
                reasoning.append(
                    f"Fixed-income / Debt NAV stability: 1Y return {eff_1y:+.1f}% ({stats.get('source', 'NAV')})."
                )
            elif ret_3m is not None and ret_1y is not None:
                alpha_3m = float(ret_3m) - nifty_3m
                score = 62.0 + np.clip(alpha_3m * 1.4, -14.0, 16.0) + np.clip((float(ret_1y) - 11.0) * 0.6, -12.0, 14.0)
                reasoning.append(
                    f"Trailing NAV performance: 3M {float(ret_3m):+.1f}% (vs NIFTY {nifty_3m:+.1f}%), 1Y {float(ret_1y):+.1f}% ({stats.get('source', 'NAV')})."
                )
            else:
                # Fallback when AMFI trailing history couldn't be matched — score conservatively on unrealized P&L + cost
                score = 60.0 + np.clip(pnl_pct * 0.35, -10.0, 12.0)
                reasoning.append(f"Valued via {stats.get('source', 'NAV')} (unrealized P&L {pnl_pct:+.1f}%; AMFI trailing series unavailable).")

            if expense <= 0.30:
                score += 6.0
            elif expense > 0.90:
                score -= 7.0
            if "regular" in fund_name.lower():
                score -= 12.0
            reasoning.append(
                f"Expense ratio ~{expense:.2f}% ({'low-cost Direct/Index structure' if expense <= 0.65 else 'monitor fee drag'})."
            )

            is_active_large = (not is_debt) and ("large" in category.lower() or "bluechip" in fund_name.lower()) and "index" not in fund_name.lower()
            alpha_for_overlap = (float(ret_3m) - nifty_3m) if ret_3m is not None else 0.0
            if "regular" in fund_name.lower():
                risk_flags.append("Regular Plan detected — switch to Direct Plan on Coin to save ~0.8–1.2% annual commission drag.")
            if is_active_large and direct_large_cap_pct > 20.0 and alpha_for_overlap < 1.5:
                score -= 14.0
                risk_flags.append(
                    f"High portfolio overlap: Active Large Cap MF lagging/matching NIFTY while direct Kite Large Caps already form {direct_large_cap_pct:.1f}% of book."
                )

            score = round(float(np.clip(score, 20.0, 95.0)), 1)
            if score >= 74:
                action = "ACCUMULATE"
                reasoning.append("Strong risk-adjusted category leadership; continue or step up Coin SIP.")
            elif score >= 58:
                action = "HOLD"
                reasoning.append("Solid core fund allocation; maintain current SIP/holding.")
            elif score >= 45:
                action = "TRIM"
                reasoning.append("Sub-optimal alpha/overlap relative to low-cost index or high-conviction direct picks; consider shifting.")
            else:
                action = "SELL"
                reasoning.append("Persistent underperformance or fee/overlap drag; exit in tax-efficient tranches.")

            if is_debt:
                tax_note = "Debt MF gains taxed at income slab rate (post-Apr 2023 rules)"
                t_low, t_high = round(nav * 1.06, 2), round(nav * 1.08, 2)
            else:
                if holding_days is None:
                    tax_note = "Check Coin holding period & exit load before redeeming (STCG 20% < 12M; LTCG 12.5% > 12M)"
                elif int(holding_days) >= 365:
                    tax_note = "LTCG eligible (>12M equity MF)"
                else:
                    tax_note = f"STCG + potential 1% exit load (~{int(holding_days)}d held)"
                if action in ("ACCUMULATE", "HOLD"):
                    t_low, t_high = round(nav * 1.09, 2), round(nav * 1.18, 2)
                else:
                    t_low, t_high = None, None

            mf_conf = 78.0 if (ret_3m is not None and (score >= 68 or score < 46)) else (66.0 if ret_3m is not None else 55.0)
            mf_tier = "High" if mf_conf >= 74 else ("Medium" if mf_conf >= 58 else "Low")

            mf_recs.append(
                PortfolioHoldingRecommendation(
                    instrument_type="MUTUAL_FUND",
                    source_platform="Coin",
                    symbol=sym,
                    name=fund_name,
                    industry_or_category=category,
                    cap_category=cap_cat,
                    quantity=round(qty, 3),
                    avg_price=round(avg_nav, 2),
                    ltp=round(nav, 2),
                    invested_value=round(inv_val, 2),
                    current_value=round(curr_val, 2),
                    pnl_abs=round(pnl_abs, 2),
                    pnl_pct=round(pnl_pct, 2),
                    weight_pct=round(weight_pct, 2),
                    composite_score=score,
                    action=action,
                    confidence_score=mf_conf,
                    confidence_tier=mf_tier,
                    target_low=t_low,
                    target_high=t_high,
                    stop_loss_low=None,
                    stop_loss_high=None,
                    reasoning=reasoning[:3],
                    risk_flags=risk_flags[:3],
                    tax_note=tax_note,
                )
            )

        # 7. Generate Concrete Shifting / Rebalancing Suggestions
        sector_alloc = {
            k: round((v / max(total_eq_val, 1.0)) * 100.0, 1)
            for k, v in sorted(sector_vals.items(), key=lambda x: x[1], reverse=True)
        }
        cap_alloc = {
            k: round((v / grand_total_val) * 100.0, 1)
            for k, v in sorted(cap_vals.items(), key=lambda x: x[1], reverse=True)
        }

        shifts = self._generate_shift_suggestions(
            equity_recs=equity_recs,
            mf_recs=mf_recs,
            top_candidates=top_candidates,
            sector_alloc=sector_alloc,
        )

        # 8. Portfolio Health & Summary KPIs
        all_recs = equity_recs + mf_recs
        weighted_score = (
            sum(r.composite_score * r.current_value for r in all_recs) / grand_total_val
            if all_recs
            else 50.0
        )
        max_sec_pct = max(sector_alloc.values()) if sector_alloc else 0.0
        conc_risk = "High" if max_sec_pct > 35 else ("Moderate" if max_sec_pct > 25 else "Low")

        action_counts = {"ACCUMULATE": 0, "HOLD": 0, "TRIM": 0, "SELL": 0}
        for r in all_recs:
            action_counts[r.action] = action_counts.get(r.action, 0) + 1

        summary = PortfolioSummary(
            data_mode=data_mode,
            total_invested=round(actual_total_inv, 2),
            total_current_value=round(actual_total_val, 2),
            total_pnl_abs=round(actual_total_val - actual_total_inv, 2),
            total_pnl_pct=round(((actual_total_val - actual_total_inv) / actual_total_inv) * 100.0, 2) if actual_total_inv > 0 else 0.0,
            equity_value=round(total_eq_val, 2),
            mutual_fund_value=round(total_mf_val, 2),
            equity_pct=round((total_eq_val / actual_total_val) * 100.0, 1) if actual_total_val > 0 else 0.0,
            mutual_fund_pct=round((total_mf_val / actual_total_val) * 100.0, 1) if actual_total_val > 0 else 0.0,
            concentration_risk=conc_risk,
            portfolio_health_score=round(weighted_score, 1),
            cap_allocation=cap_alloc,
            sector_allocation=sector_alloc,
            action_counts=action_counts,
        )

        source_name = (
            "Zerodha Kite + Coin Live"
            if data_mode == "LIVE_KITE_COIN"
            else ("Uploaded Zerodha CSV + Live NSE Prices" if data_mode == "CSV_UPLOAD" else "Demo Kite/Coin Holdings + Live NSE/AMFI Prices")
        )
        freshness = compute_freshness(oldest_ts, source_name)

        verification = verify_portfolio_recommendations(
            equities=equity_recs,
            mfs=mf_recs,
            shifts=shifts,
            sector_allocation=sector_alloc,
            freshness=freshness,
        )

        # Sort equities & MFs so SELL/TRIM alerts surface clearly at top, followed by largest weights
        order_rank = {"SELL": 0, "TRIM": 1, "ACCUMULATE": 2, "HOLD": 3}
        equity_recs.sort(key=lambda r: (order_rank.get(r.action, 9), -r.current_value))
        mf_recs.sort(key=lambda r: (order_rank.get(r.action, 9), -r.current_value))

        return PortfolioAnalysisResponse(
            generated_at_utc=datetime.now(timezone.utc).isoformat(),
            summary=summary,
            equity_holdings=equity_recs,
            coin_mf_holdings=mf_recs,
            shift_suggestions=shifts,
            verification=verification,
            freshness=freshness,
        )

    def _generate_shift_suggestions(
        self,
        equity_recs: List[PortfolioHoldingRecommendation],
        mf_recs: List[PortfolioHoldingRecommendation],
        top_candidates: List[Any],
        sector_alloc: Dict[str, float],
    ) -> List[ShiftSuggestion]:
        """Generate risk-bucket-preserving shifts:
        - Kite direct equities -> stronger diversifying Kite direct equities
        - Coin mutual funds -> better low-cost diversified Coin mutual funds (NEVER single stocks!)
        """
        shifts: List[ShiftSuggestion] = []
        held_eq_syms = {r.symbol for r in equity_recs}
        held_mf_names_lower = {r.name.lower() for r in mf_recs}
        used_eq_targets = set()
        used_mf_targets = set()

        # 1. Kite Equity -> Kite Equity shifts
        eq_donors = [r for r in equity_recs if r.action in ("SELL", "TRIM")]
        eq_donors.sort(key=lambda r: (0 if r.action == "SELL" else 1, r.composite_score))

        for donor in eq_donors[:4]:
            trim_pct = 100.0 if donor.action == "SELL" else 40.0
            freed_inr = round(donor.current_value * (trim_pct / 100.0), 0)
            if freed_inr < 5000:
                continue

            best_target = None
            for cand in top_candidates:
                if cand.symbol in used_eq_targets or cand.symbol == donor.symbol:
                    continue
                if cand.composite_score < donor.composite_score + 6.0:
                    continue
                cand_sec_wt = sector_alloc.get(cand.industry, 0.0)
                if cand.symbol not in held_eq_syms and cand_sec_wt < 22.0:
                    best_target = cand
                    break

            if best_target is None:
                for cand in top_candidates:
                    if cand.symbol not in used_eq_targets and cand.symbol != donor.symbol and cand.composite_score > donor.composite_score + 5.0:
                        best_target = cand
                        break

            if best_target is None:
                continue

            used_eq_targets.add(best_target.symbol)
            delta = round(best_target.composite_score - donor.composite_score, 1)
            priority = "HIGH" if (donor.action == "SELL" or delta >= 18) else ("MEDIUM" if delta >= 10 else "LOW")
            div_note = (
                f"Kite Equity → Kite Equity: Adds exposure to {best_target.industry} ({best_target.cap_category}), currently {sector_alloc.get(best_target.industry, 0.0):.1f}% of equity book."
            )
            shifts.append(
                ShiftSuggestion(
                    priority=priority,
                    shift_type="EQUITY_TO_EQUITY",
                    from_symbol=donor.symbol,
                    from_name=donor.name,
                    from_platform="Kite",
                    suggested_trim_pct=trim_pct,
                    estimated_capital_inr=freed_inr,
                    to_symbol=best_target.symbol,
                    to_name=best_target.name,
                    to_platform="Kite",
                    to_industry=best_target.industry,
                    to_cap_category=best_target.cap_category,
                    rationale=(
                        f"{donor.action} {donor.symbol} (score {donor.composite_score:.1f}) and rotate ₹{freed_inr:,.0f} into "
                        f"{best_target.symbol} (score {best_target.composite_score:.1f}, target ₹{best_target.target_low:,.0f}–₹{best_target.target_high:,.0f}, "
                        f"{best_target.expected_upside_pct:+.1f}% base upside)."
                    ),
                    score_improvement=delta,
                    diversification_impact=div_note,
                )
            )

        # 2. Coin Mutual Fund -> Coin Mutual Fund shifts (preserves diversified MF safety bucket!)
        mf_donors = [r for r in mf_recs if r.action in ("SELL", "TRIM")]
        mf_donors.sort(key=lambda r: (0 if r.action == "SELL" else 1, r.composite_score))

        for donor in mf_donors[:3]:
            trim_pct = 100.0 if donor.action == "SELL" else 50.0
            freed_inr = round(donor.current_value * (trim_pct / 100.0), 0)
            if freed_inr < 5000:
                continue

            # Pick a better same-or-safer risk Coin Direct MF that isn't already held
            donor_cat_low = donor.industry_or_category.lower()
            preferred_order = []
            for mf in RECOMMENDED_COIN_MFS:
                if mf["symbol"] in used_mf_targets:
                    continue
                if any(mf["name"].split("-")[0].strip().lower() in h for h in held_mf_names_lower):
                    continue
                if mf["quality_score"] < donor.composite_score + 6.0:
                    continue
                # Match category safely: Large Cap -> Nifty 50 Index; Mid/Small -> Midcap 150 Index or Flexi Cap; Debt -> Short Term Debt
                cat_match = 0
                if "debt" in donor_cat_low and "debt" in mf["category"].lower():
                    cat_match = 3
                elif "large" in donor_cat_low and "nifty 50" in mf["name"].lower():
                    cat_match = 3
                elif "mid" in donor_cat_low and ("mid" in mf["category"].lower() or "flexi" in mf["category"].lower()):
                    cat_match = 3
                elif "small" in donor_cat_low and ("flexi" in mf["category"].lower() or "mid" in mf["category"].lower()):
                    cat_match = 2
                elif "debt" not in mf["category"].lower():
                    cat_match = 1
                preferred_order.append((cat_match, mf["quality_score"], mf))

            if not preferred_order:
                continue
            preferred_order.sort(key=lambda x: (x[0], x[1]), reverse=True)
            target_mf = preferred_order[0][2]
            used_mf_targets.add(target_mf["symbol"])

            delta = round(target_mf["quality_score"] - donor.composite_score, 1)
            priority = "HIGH" if (donor.action == "SELL" or delta >= 18) else ("MEDIUM" if delta >= 10 else "LOW")
            shifts.append(
                ShiftSuggestion(
                    priority=priority,
                    shift_type="MF_TO_MF",
                    from_symbol=donor.symbol,
                    from_name=donor.name,
                    from_platform="Coin",
                    suggested_trim_pct=trim_pct,
                    estimated_capital_inr=freed_inr,
                    to_symbol=target_mf["symbol"],
                    to_name=target_mf["name"],
                    to_platform="Coin",
                    to_industry=target_mf["category"],
                    to_cap_category=target_mf["cap_category"],
                    rationale=(
                        f"{donor.action} {donor.name} (score {donor.composite_score:.1f}) and switch ₹{freed_inr:,.0f} on Coin into "
                        f"{target_mf['name']} (score {target_mf['quality_score']:.1f}, TER {target_mf['expense_ratio']:.2f}%). {target_mf['note']}"
                    ),
                    score_improvement=delta,
                    diversification_impact="Coin MF → Coin MF: Preserves your diversified mutual fund safety sleeve while lowering fee/overlap drag.",
                )
            )

        return shifts

    @staticmethod
    def _infer_mf_category(name: str) -> str:
        low = name.lower()
        if "small" in low:
            return "Small Cap Equity"
        if "mid" in low:
            return "Mid Cap Equity"
        if "flexi" in low or "multi" in low:
            return "Flexi Cap Equity"
        if "index" in low or "nifty" in low:
            return "Index Large Cap"
        if "elss" in low or "tax" in low:
            return "ELSS Tax Saver"
        if "debt" in low or "liquid" in low or "gilt" in low:
            return "Debt / Fixed Income"
        return "Large Cap Equity"

    @staticmethod
    def _infer_mf_cap(name: str) -> str:
        low = name.lower()
        if "small" in low:
            return "Small Cap"
        if "mid" in low:
            return "Mid Cap"
        if "flexi" in low or "multi" in low:
            return "Large & Mid Cap"
        return "Large Cap"


portfolio_advisor_service = PortfolioAdvisorService()
