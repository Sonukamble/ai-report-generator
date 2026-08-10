"""Offline heuristic extractor used when GEMINI_API_KEY is unset."""

from __future__ import annotations

import re
from datetime import date

from ai_report_generator.schemas.report import (
    AnalystInfo,
    CompanyData,
    ConsolidatedFinancials,
    EstimatesSnapshotRow,
    FinancialYearSeries,
    IdentifierTable,
    KeyChanges,
    NarrativeContent,
    PriceBox,
    PricePerformanceRow,
    QuarterlyFinancialsRow,
    Rating,
    ReportHeader,
    ResearchReport,
    ShareholdingRow,
    TrendChart,
    TrendChartPoint,
)


def _find_floats(text: str, pattern: str, limit: int = 8) -> list[float]:
    found = re.findall(pattern, text, flags=re.IGNORECASE)
    out: list[float] = []
    for item in found:
        try:
            raw = item if isinstance(item, str) else item[0]
            out.append(float(str(raw).replace(",", "")))
        except (TypeError, ValueError):
            continue
        if len(out) >= limit:
            break
    return out


def _first_sentence_block(text: str, max_chars: int = 520) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return "Company description was not available in the uploaded document."
    return cleaned[:max_chars].rsplit(" ", 1)[0] + "..."


class HeuristicExtractor:
    """Best-effort structured fill from raw text when Gemini is unavailable."""

    def extract(self, company_name: str, document_text: str) -> ResearchReport:
        text = document_text
        revenues = _find_floats(
            text,
            r"(?:revenue|sales|total income)[^\d]{0,40}([\d,]+\.?\d*)",
            limit=6,
        )
        ebitdas = _find_floats(
            text,
            r"(?:ebitda)[^\d]{0,40}([\d,]+\.?\d*)",
            limit=6,
        )
        pats = _find_floats(
            text,
            r"(?:\bpat\b|net profit|profit after tax)[^\d]{0,40}([\d,]+\.?\d*)",
            limit=6,
        )
        margins = _find_floats(
            text,
            r"(?:ebitda margin|margin)[^\d]{0,20}([\d,]+\.?\d*)\s*%",
            limit=4,
        )
        growths = _find_floats(
            text,
            r"([\d,]+\.?\d*)\s*%\s*(?:yoy|yo y)",
            limit=6,
        )

        fy_labels = ["FY24A", "FY25A", "FY26E"]
        sales_vals = (revenues + [None, None, None])[:3]
        ebitda_vals = (ebitdas + [None, None, None])[:3]
        pat_vals = (pats + [None, None, None])[:3]

        highlights = []
        for label, series in (("Revenue", revenues), ("EBITDA", ebitdas), ("PAT", pats)):
            if series:
                highlights.append(f"{label} figure observed in source: Rs. {series[0]:,.1f} cr (as extracted).")
        if growths:
            highlights.append(f"YoY growth figures referenced in source include {growths[0]:.1f}%.")
        if margins:
            highlights.append(f"Margin reference observed around {margins[0]:.1f}%.")
        if not highlights:
            highlights = [
                "Source document did not expose clean numeric tables; fields left blank where unknown.",
                "Narrative sections summarize available qualitative context from the upload.",
            ]

        detailed = list(highlights)
        detailed.append(
            "This report was generated in offline heuristic mode because GEMINI_API_KEY was not configured."
        )
        detailed.append(
            "Re-run with a valid Gemini key for fuller AI extraction of tables, estimates, and outlook."
        )

        outlook = (
            f"{company_name} context was processed from the uploaded document. "
            "Where complete broker-style estimates were unavailable, template fields are marked '--'. "
            "Overall tone follows disclosed operating commentary in the source materials."
        )

        trend_charts = [
            TrendChart(
                title="Revenue",
                bar_label="Rs cr",
                line_label="YoY %",
                points=[
                    TrendChartPoint(period_label=f"P{i+1}", bar_value=v, line_value=growths[i] if i < len(growths) else None)
                    for i, v in enumerate(revenues[:4])
                ] or [],
            ),
            TrendChart(
                title="EBITDA",
                bar_label="Rs cr",
                line_label="Margin %",
                points=[
                    TrendChartPoint(
                        period_label=f"P{i+1}",
                        bar_value=v,
                        line_value=margins[i] if i < len(margins) else None,
                    )
                    for i, v in enumerate(ebitdas[:4])
                ] or [],
            ),
            TrendChart(
                title="PAT",
                bar_label="Rs cr",
                line_label="YoY %",
                points=[
                    TrendChartPoint(period_label=f"P{i+1}", bar_value=v, line_value=None)
                    for i, v in enumerate(pats[:4])
                ] or [],
            ),
        ]

        pnl = FinancialYearSeries(
            fy_labels=fy_labels,
            rows={
                "Sales": sales_vals,
                "EBITDA": ebitda_vals,
                "Adj. PAT": pat_vals,
            },
        )
        empty = FinancialYearSeries(fy_labels=fy_labels, rows={})

        return ResearchReport(
            header=ReportHeader(
                company_name=company_name,
                sector=None,
                report_subtitle="Result / Investor Update",
                report_date=date.today(),
                rating=Rating.HOLD,
            ),
            key_changes=KeyChanges(),
            price_box=PriceBox(),
            identifiers=IdentifierTable(),
            company_data=CompanyData(),
            shareholding=[
                ShareholdingRow(category="Promoters"),
                ShareholdingRow(category="FII's"),
                ShareholdingRow(category="MFs/Institutions"),
                ShareholdingRow(category="Public"),
                ShareholdingRow(category="Others"),
                ShareholdingRow(category="Total", q_minus_2=100, q_minus_1=100, q_latest=100),
            ],
            price_performance=[
                PricePerformanceRow(metric="Absolute Return"),
                PricePerformanceRow(metric="Absolute Sensex"),
                PricePerformanceRow(metric="Relative Return"),
            ],
            estimates_snapshot=[
                EstimatesSnapshotRow(metric="Sales", fy_labels=fy_labels, values=sales_vals),
                EstimatesSnapshotRow(metric="EBITDA", fy_labels=fy_labels, values=ebitda_vals),
                EstimatesSnapshotRow(metric="PAT Adjusted", fy_labels=fy_labels, values=pat_vals),
            ],
            quarterly_financials=[
                QuarterlyFinancialsRow(
                    metric="Sales",
                    latest_q=revenues[0] if revenues else None,
                    yoy_growth_pct=growths[0] if growths else None,
                ),
                QuarterlyFinancialsRow(
                    metric="EBITDA",
                    latest_q=ebitdas[0] if ebitdas else None,
                ),
                QuarterlyFinancialsRow(
                    metric="Margin (%)",
                    latest_q=margins[0] if margins else None,
                ),
                QuarterlyFinancialsRow(
                    metric="Adj PAT",
                    latest_q=pats[0] if pats else None,
                ),
            ],
            narrative=NarrativeContent(
                company_description=_first_sentence_block(text),
                key_highlights_summary=highlights[:6],
                key_highlights_detailed=detailed[:8],
                outlook_and_valuation=outlook,
            ),
            trend_charts=trend_charts,
            consolidated_financials=ConsolidatedFinancials(
                profit_and_loss=pnl,
                balance_sheet=empty,
                cashflow=empty,
                ratios_profitability=FinancialYearSeries(
                    fy_labels=fy_labels,
                    rows={"EBITDA margin (%)": (margins + [None, None, None])[:3]},
                ),
                ratios_working_capital=empty,
                ratios_turnover_leverage=empty,
                ratios_valuation=empty,
            ),
            analyst=AnalystInfo(analyst_name="Research Desk", firm_name="Bull AI Research"),
        )
