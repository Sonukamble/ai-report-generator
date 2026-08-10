from datetime import date
from pathlib import Path

import pymupdf

from ai_report_generator.schemas.report import (
    AnalystInfo,
    ChangeDirection,
    CompanyData,
    EstimateChangeRow,
    EstimatesSnapshotRow,
    IdentifierTable,
    KeyChanges,
    NarrativeContent,
    PriceBox,
    PriceChartPoint,
    PricePerformanceRow,
    QuarterlyFinancialsRow,
    Rating,
    ReportHeader,
    ResearchReport,
    ShareholdingRow,
    StockType,
    TrendChart,
    TrendChartPoint,
)
from ai_report_generator.services.pdf_builder import build_pdf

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
    identifiers=IdentifierTable(
        stock_type=StockType.LARGE_CAP,
        bloomberg_code="ETERNAL:IN",
        sensex_level=81334,
        nse_code="ETERNAL",
        bse_code="543320",
        time_frame="12 Months",
    ),
    company_data=CompanyData(
        market_cap_cr=295735,
        week52_high=314,
        week52_low=190,
        enterprise_value_cr=294166,
        outstanding_shares_cr=965,
        free_float_pct=71.9,
        avg_volume_6m_cr=6.1,
        beta=1.0,
        face_value=1.0,
    ),
    shareholding=[
        ShareholdingRow(category="Promoters", q_minus_2=0, q_minus_1=0, q_latest=0),
        ShareholdingRow(category="FII's", q_minus_2=47.3, q_minus_1=44.4, q_latest=42.3),
        ShareholdingRow(category="MFs/Institutions", q_minus_2=20.5, q_minus_1=23.6, q_latest=26.6),
        ShareholdingRow(category="Public", q_minus_2=8.0, q_minus_1=8.5, q_latest=7.6),
        ShareholdingRow(category="Others", q_minus_2=24.1, q_minus_1=23.6, q_latest=23.5),
        ShareholdingRow(category="Total", q_minus_2=100, q_minus_1=100, q_latest=100),
    ],
    price_performance=[
        PricePerformanceRow(metric="Absolute Return", m3=32.1, m6=44.8, y1=39.7),
        PricePerformanceRow(metric="Absolute Sensex", m3=3.0, m6=7.9, y1=2.5),
        PricePerformanceRow(metric="Relative Return", m3=29.2, m6=36.9, y1=37.1),
    ],
    price_chart=[
        PriceChartPoint(period_label=m, stock_indexed=100 + i * 3, benchmark_indexed=100 + i)
        for i, m in enumerate(["Jul-24", "Oct-24", "Jan-25", "Apr-25", "Jul-25"])
    ],
    estimates_snapshot=[
        EstimatesSnapshotRow(metric="Sales", fy_labels=["FY25A", "FY26E", "FY27E"], values=[20243, 35020, 54632]),
        EstimatesSnapshotRow(metric="Growth (%)", fy_labels=["FY25A", "FY26E", "FY27E"], values=[67.1, 73.0, 56.0]),
        EstimatesSnapshotRow(metric="EBITDA", fy_labels=["FY25A", "FY26E", "FY27E"], values=[637, 1248, 3575]),
        EstimatesSnapshotRow(metric="EBITDA Margin (%)", fy_labels=["FY25A", "FY26E", "FY27E"], values=[3.1, 3.6, 6.5]),
        EstimatesSnapshotRow(metric="PAT Adjusted", fy_labels=["FY25A", "FY26E", "FY27E"], values=[527, 927, 2643]),
    ],
    quarterly_financials=[
        QuarterlyFinancialsRow(metric="Sales", latest_q=7167, yoy_q=4206, yoy_growth_pct=70.4, prior_q=5833, qoq_growth_pct=22.9),
        QuarterlyFinancialsRow(metric="EBITDA", latest_q=115, yoy_q=177, yoy_growth_pct=-35.0, prior_q=72, qoq_growth_pct=59.7),
        QuarterlyFinancialsRow(metric="Margin (%)", latest_q=1.6, yoy_q=4.2, prior_q=1.2),
        QuarterlyFinancialsRow(metric="Adj PAT", latest_q=25, yoy_q=253, yoy_growth_pct=-90.1, prior_q=39, qoq_growth_pct=-35.9),
    ],
    narrative=NarrativeContent(
        company_description=(
            "Eternal Limited, formerly Zomato Limited, operates as an online food delivery company. "
            "It runs a B2C platform under the Zomato brand. The company also operates Hyperpure and Blinkit, "
            "organises events, provides payment services and engages in investment activities."
        ),
        key_highlights_summary=[
            "Consolidated revenue from operations surged 70.4% YoY in Q1FY26 to Rs. 7,167cr as all segments demonstrated robust growth.",
            "Revenue from the quick commerce business soared 154.8% YoY to Rs. 2,400cr.",
            "EBITDA fell 35.0% YoY to Rs. 115cr in Q1FY26; EBITDA margin declined 260bps to 1.6%.",
            "Reported PAT plunged 90.1% YoY to Rs. 25cr in Q1FY26 because of lower EBITDA.",
            "Blinkit added 243 new stores in Q1FY26, taking the total to 1,544 stores.",
        ],
        key_highlights_detailed=[
            "NOV growth in food delivery edged lower to 13% YoY in Q1FY26.",
            "Blinkit NOV grew 127% YoY.",
        ],
        outlook_and_valuation=(
            "Eternal Limited is poised for long-term growth and improved profitability, driven by its strong "
            "market position and growth prospects in the quick commerce business (QCB). However, the stock's "
            "significant run-up in price and rich valuations limit the upside potential from current levels. "
            "Therefore, we downgrade our rating on the stock to HOLD from BUY with a revised target price of "
            "Rs. 337, based on 6x FY27 price/sales."
        ),
    ),
    trend_charts=[
        TrendChart(
            title="Revenue",
            bar_label="Rs cr",
            line_label="QoQ %",
            points=[
                TrendChartPoint(period_label="Q1FY25", bar_value=4206, line_value=20),
                TrendChartPoint(period_label="Q4FY25", bar_value=5833, line_value=15),
                TrendChartPoint(period_label="Q1FY26", bar_value=7167, line_value=22.9),
            ],
        ),
        TrendChart(
            title="EBITDA",
            bar_label="Rs cr",
            line_label="Margin %",
            points=[
                TrendChartPoint(period_label="Q1FY25", bar_value=177, line_value=4.2),
                TrendChartPoint(period_label="Q4FY25", bar_value=72, line_value=1.2),
                TrendChartPoint(period_label="Q1FY26", bar_value=115, line_value=1.6),
            ],
        ),
    ],
    estimate_changes=[
        EstimateChangeRow(
            metric="Revenue",
            old_fy1=30738,
            old_fy2=41743,
            new_fy1=35020,
            new_fy2=54632,
            change_pct_fy1=13.9,
            change_pct_fy2=30.9,
        ),
        EstimateChangeRow(
            metric="EBITDA",
            old_fy1=1686,
            old_fy2=3959,
            new_fy1=1248,
            new_fy2=3575,
            change_pct_fy1=-25.9,
            change_pct_fy2=-9.7,
        ),
    ],
    analyst=AnalystInfo(analyst_name="Gopika Gopan"),
)

out = Path(r"E:\Workarea\Bull AI assessment\test_research_report.pdf")
out.write_bytes(build_pdf(sample))
print("wrote", out, out.stat().st_size)

doc = pymupdf.open(out)
pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(1.4, 1.4))
pix.save("examples/_ours_p1.png")
print("preview saved")
