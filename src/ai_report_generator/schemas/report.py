"""
Pydantic schema for a Geojit-style equity research report.

Design goals:
- Every field maps 1:1 to a cell/box in the sample PDF (see report_structure.md).
- Everything financial is Optional[...] so partial/missing extraction
  doesn't break generation -- the PDF layer decides how to render "missing"
  (e.g. render "--" instead of crashing or printing 0).
- Chart data is stored as plain structured points, not images, so the
  rendering layer (matplotlib/plotly/chart.js) is swappable.
- One top-level `ResearchReport` object is the single artifact you pass
  into the PDF-generation step. Serialize it to JSON for storage/caching.
"""

from __future__ import annotations
from datetime import date
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


# ---------------------------------------------------------------------------
# Shared enums
# ---------------------------------------------------------------------------

class Rating(str, Enum):
    BUY = "BUY"
    ACCUMULATE = "ACCUMULATE"
    HOLD = "HOLD"
    REDUCE = "REDUCE"
    SELL = "SELL"
    NOT_RATED = "Not rated/Neutral"


class ChangeDirection(str, Enum):
    UPGRADE = "upgrade"
    NO_CHANGE = "no_change"
    DOWNGRADE = "downgrade"


class StockType(str, Enum):
    LARGE_CAP = "Large Cap"
    MID_CAP = "Mid Cap"
    SMALL_CAP = "Small Cap"


# ---------------------------------------------------------------------------
# Page 1 — header / snapshot
# ---------------------------------------------------------------------------

class ReportHeader(BaseModel):
    report_tag: str = "Retail Equity Research"
    company_name: str
    sector: Optional[str] = None
    report_subtitle: Optional[str] = None  # e.g. "Q1FY26 Result Update"
    report_date: date
    rating: Rating


class KeyChanges(BaseModel):
    target_change: ChangeDirection = ChangeDirection.NO_CHANGE
    rating_change: ChangeDirection = ChangeDirection.NO_CHANGE
    earnings_change: ChangeDirection = ChangeDirection.NO_CHANGE


class PriceBox(BaseModel):
    target_price: Optional[float] = None
    cmp: Optional[float] = None
    return_pct: Optional[float] = None


class IdentifierTable(BaseModel):
    stock_type: Optional[StockType] = None
    bloomberg_code: Optional[str] = None
    sensex_level: Optional[float] = None
    nse_code: Optional[str] = None
    bse_code: Optional[str] = None
    time_frame: Optional[str] = "12 Months"


class CompanyData(BaseModel):
    market_cap_cr: Optional[float] = None
    week52_high: Optional[float] = None
    week52_low: Optional[float] = None
    enterprise_value_cr: Optional[float] = None
    outstanding_shares_cr: Optional[float] = None
    free_float_pct: Optional[float] = None
    dividend_yield_pct: Optional[float] = None
    avg_volume_6m_cr: Optional[float] = None
    beta: Optional[float] = None
    face_value: Optional[float] = None


class ShareholdingRow(BaseModel):
    """One row of shareholding %, tracked across the last 3 quarters."""
    category: str  # "Promoters", "FII's", "MFs/Institutions", "Public", "Others", "Total"
    q_minus_2: Optional[float] = None
    q_minus_1: Optional[float] = None
    q_latest: Optional[float] = None


class PricePerformanceRow(BaseModel):
    metric: str  # "Absolute Return", "Absolute Sensex", "Relative Return"
    m3: Optional[float] = None
    m6: Optional[float] = None
    y1: Optional[float] = None


class PriceChartPoint(BaseModel):
    period_label: str  # e.g. "Jul-24"
    stock_indexed: Optional[float] = None
    benchmark_indexed: Optional[float] = None


class EstimatesSnapshotRow(BaseModel):
    """One financial metric across FY(A)/FY(E)/FY(E) columns shown on page 1."""
    metric: str  # "Sales", "EBITDA", "PAT Adjusted", ...
    fy_labels: list[str]  # e.g. ["FY25A", "FY26E", "FY27E"]
    values: list[Optional[float]]


class QuarterlyFinancialsRow(BaseModel):
    metric: str  # "Sales", "EBITDA", "Margin (%)", "EBIT", "PBT", "Rep. PAT", "Adj PAT", "Adj. EPS"
    latest_q: Optional[float] = None
    yoy_q: Optional[float] = None
    yoy_growth_pct: Optional[float] = None
    prior_q: Optional[float] = None
    qoq_growth_pct: Optional[float] = None


# ---------------------------------------------------------------------------
# Page 2 — highlights & trend charts
# ---------------------------------------------------------------------------

class TrendChartPoint(BaseModel):
    period_label: str  # e.g. "Q1FY26"
    bar_value: Optional[float] = None    # e.g. Revenue in Rs cr
    line_value: Optional[float] = None   # e.g. QoQ growth % or margin %


class TrendChart(BaseModel):
    title: str  # "Revenue", "Gross Order Value", "EBITDA", "PAT"
    bar_label: str
    line_label: str
    points: list[TrendChartPoint] = Field(default_factory=list)


class EstimateChangeRow(BaseModel):
    metric: str  # "Revenue", "EBITDA", "Margins (%)", "Adj. PAT", "EPS"
    old_fy1: Optional[float] = None
    old_fy2: Optional[float] = None
    new_fy1: Optional[float] = None
    new_fy2: Optional[float] = None
    change_pct_fy1: Optional[float] = None
    change_pct_fy2: Optional[float] = None


# ---------------------------------------------------------------------------
# Page 3 — 5-year consolidated financials
# ---------------------------------------------------------------------------

class FinancialYearSeries(BaseModel):
    """
    Generic container for a 5-year financial table (P&L / BS / CF / Ratios).
    `fy_labels` gives the column headers (e.g. FY23A..FY27E) and each row
    holds one value per label, so tables of arbitrary years work unmodified.
    """
    fy_labels: list[str]
    rows: dict[str, list[Optional[float]]]
    # e.g. {"Sales": [7079, 12114, 20243, 35020, 54632], "EBITDA": [...], ...}


class ConsolidatedFinancials(BaseModel):
    profit_and_loss: FinancialYearSeries
    balance_sheet: FinancialYearSeries
    cashflow: FinancialYearSeries
    ratios_profitability: FinancialYearSeries
    ratios_working_capital: FinancialYearSeries
    ratios_turnover_leverage: FinancialYearSeries
    ratios_valuation: FinancialYearSeries


# ---------------------------------------------------------------------------
# Page 4 — recommendation history & disclosures
# ---------------------------------------------------------------------------

class RecommendationHistoryEntry(BaseModel):
    rec_date: date
    rating: Rating
    target: Optional[float] = None


class RatingCriteriaRow(BaseModel):
    rating_label: str  # "Buy", "Accumulate", "Hold", "Reduce/sell"
    large_cap: Optional[str] = None
    mid_cap: Optional[str] = None
    small_cap: Optional[str] = None


class AnalystInfo(BaseModel):
    analyst_name: str
    firm_name: str = "Bull AI Research"


# ---------------------------------------------------------------------------
# Narrative content (LLM-generated free text, mapped explicitly to sections)
# ---------------------------------------------------------------------------

class NarrativeContent(BaseModel):
    company_description: Optional[str] = None
    key_highlights_summary: list[str] = Field(default_factory=list)   # page 1 bullets
    key_highlights_detailed: list[str] = Field(default_factory=list)  # page 2 bullets
    outlook_and_valuation: Optional[str] = None


# ---------------------------------------------------------------------------
# Top-level report object
# ---------------------------------------------------------------------------

class ResearchReport(BaseModel):
    header: ReportHeader
    key_changes: KeyChanges = KeyChanges()
    price_box: PriceBox = PriceBox()
    identifiers: IdentifierTable = IdentifierTable()
    company_data: CompanyData = CompanyData()
    shareholding: list[ShareholdingRow] = Field(default_factory=list)
    price_performance: list[PricePerformanceRow] = Field(default_factory=list)
    price_chart: list[PriceChartPoint] = Field(default_factory=list)
    estimates_snapshot: list[EstimatesSnapshotRow] = Field(default_factory=list)
    quarterly_financials: list[QuarterlyFinancialsRow] = Field(default_factory=list)

    narrative: NarrativeContent = NarrativeContent()
    trend_charts: list[TrendChart] = Field(default_factory=list)
    estimate_changes: list[EstimateChangeRow] = Field(default_factory=list)

    consolidated_financials: Optional[ConsolidatedFinancials] = None

    recommendation_history: list[RecommendationHistoryEntry] = Field(default_factory=list)
    rating_criteria: list[RatingCriteriaRow] = Field(default_factory=list)
    analyst: Optional[AnalystInfo] = None

    model_config = ConfigDict(use_enum_values=True)


# ---------------------------------------------------------------------------
# Quick self-test: build a minimal report from the Eternal Ltd. sample
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sample = ResearchReport(
        header=ReportHeader(
            company_name="Eternal Ltd.",
            sector="Internet & Catalogue Retail",
            report_subtitle="Q1FY26 Result Update",
            report_date=date(2025, 7, 29),
            rating=Rating.HOLD,
        ),
        key_changes=KeyChanges(
            target_change=ChangeDirection.UPGRADE,
            rating_change=ChangeDirection.DOWNGRADE,
            earnings_change=ChangeDirection.DOWNGRADE,
        ),
        price_box=PriceBox(target_price=337, cmp=306, return_pct=10),
        estimates_snapshot=[
            EstimatesSnapshotRow(
                metric="Sales",
                fy_labels=["FY25A", "FY26E", "FY27E"],
                values=[20243, 35020, 54632],
            ),
        ],
    )
    print(sample.model_dump_json(indent=2)[:600], "...")