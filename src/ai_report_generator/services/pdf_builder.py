"""Geojit-faithful ReportLab PDF builder (Eternal sample layout)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ai_report_generator.schemas.report import ResearchReport, TrendChart
from ai_report_generator.services.charts import render_price_chart, render_trend_chart

# Exact-ish Geojit palette from sample PDF fills
TEAL = colors.Color(0.027, 0.529, 0.482)          # #079787
TEAL_DARK = colors.Color(0.02, 0.42, 0.38)
TEAL_LIGHT = colors.Color(0.88, 0.95, 0.94)
ROW_GREY = colors.Color(0.949, 0.949, 0.949)
BOX_GREY = colors.Color(0.953, 0.953, 0.953)
BAR_GREY = colors.Color(0.92, 0.92, 0.92)
ORANGE = colors.Color(1.0, 0.4, 0.0)               # downgrade
GREEN = colors.Color(0.0, 0.69, 0.314)             # upgrade
BLACK = colors.black
WHITE = colors.white
MUTED = colors.HexColor("#555555")
LINE = colors.HexColor("#CFCFCF")

PAGE_W, PAGE_H = A4
LEFT_M = 10 * mm
RIGHT_M = 10 * mm
TOP_M = 8 * mm
BOTTOM_M = 14 * mm
CONTENT_W = PAGE_W - LEFT_M - RIGHT_M

# Column split matching sample (~230pt left / rest right)
LEFT_COL_W = 195
RIGHT_COL_W = CONTENT_W - LEFT_COL_W - 8
GAP = 8

FONT_REG = "GeojitSans"
FONT_BOLD = "GeojitSans-Bold"
FONT_ITALIC = "GeojitSans-Italic"


def _register_fonts() -> tuple[str, str, str]:
    candidates = [
        (
            r"C:\Windows\Fonts\ARIALN.TTF",
            r"C:\Windows\Fonts\ARIALNB.TTF",
            r"C:\Windows\Fonts\ARIALNI.TTF",
        ),
        (
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\ariali.ttf",
        ),
    ]
    for reg, bold, italic in candidates:
        if Path(reg).exists() and Path(bold).exists():
            if "GeojitSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("GeojitSans", reg))
                pdfmetrics.registerFont(TTFont("GeojitSans-Bold", bold))
                if Path(italic).exists():
                    pdfmetrics.registerFont(TTFont("GeojitSans-Italic", italic))
                else:
                    pdfmetrics.registerFont(TTFont("GeojitSans-Italic", reg))
            return "GeojitSans", "GeojitSans-Bold", "GeojitSans-Italic"
    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


FONT_REG, FONT_BOLD, FONT_ITALIC = _register_fonts()


def _fmt(value: Any, pct: bool = False, signed: bool = False) -> str:
    if value is None or value == "":
        return "--"
    if hasattr(value, "value") and not isinstance(value, (int, float, str, bool)):
        value = value.value
    if isinstance(value, str):
        # Fix accidental enum stringification like StockType.LARGE_CAP
        if value.startswith("StockType."):
            return value.split(".", 1)[1].replace("_", " ").title().replace("Cap", "Cap")
        return value
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    if pct:
        return f"{num:+.1f}%" if signed else f"{num:.1f}%"
    if abs(num) >= 100:
        text = f"{num:,.0f}"
    elif abs(num) >= 10:
        text = f"{num:,.1f}"
    else:
        text = f"{num:,.2f}"
    if signed and num > 0:
        text = f"+{text}"
    return text


def _enum_val(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "value"):
        return str(value.value)
    text = str(value)
    if "." in text and text.split(".", 1)[0] in {"Rating", "StockType", "ChangeDirection"}:
        return text.split(".", 1)[1].replace("_", " ")
    return text


def _change_marker(direction: Any) -> tuple[str, colors.Color]:
    key = _enum_val(direction).lower().replace(" ", "_")
    if key == "upgrade":
        return "▲", GREEN
    if key == "downgrade":
        return "▼", ORANGE
    return "■", MUTED


class HRFlowable(Flowable):
    def __init__(self, width: float, thickness: float = 0.8, color=TEAL) -> None:
        super().__init__()
        self.width = width
        self.height = thickness + 1
        self.thickness = thickness
        self.color = color

    def draw(self) -> None:
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 1, self.width, 1)


class SectionHeader(Flowable):
    """Teal bar with white title — Geojit table/section header look."""

    def __init__(self, text: str, width: float, height: float = 14) -> None:
        super().__init__()
        self.text = text
        self.width = width
        self.height = height

    def draw(self) -> None:
        self.canv.setFillColor(TEAL)
        self.canv.rect(0, 0, self.width, self.height, fill=1, stroke=0)
        self.canv.setFillColor(WHITE)
        self.canv.setFont(FONT_BOLD, 8)
        self.canv.drawString(4, 4, self.text)


class PDFBuilder:
    def __init__(self, report: ResearchReport) -> None:
        self.report = report
        self.styles = self._styles()

    def build(self) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_M,
            rightMargin=RIGHT_M,
            topMargin=TOP_M,
            bottomMargin=BOTTOM_M,
            title=f"{self.report.header.company_name} — Retail Equity Research",
            author="Bull AI Research",
        )
        story: list[Any] = []
        story.extend(self._page1())
        story.append(PageBreak())
        story.extend(self._page2())
        story.append(PageBreak())
        story.extend(self._page3())
        story.append(PageBreak())
        story.extend(self._page4())
        doc.build(story, onFirstPage=self._draw_chrome, onLaterPages=self._draw_chrome)
        return buf.getvalue()

    def _draw_chrome(self, canvas, doc) -> None:  # noqa: ANN001
        canvas.saveState()
        # Teal footer bar
        canvas.setFillColor(TEAL)
        canvas.rect(0, 0, PAGE_W, 11 * mm, fill=1, stroke=0)
        canvas.setFillColor(WHITE)
        canvas.setFont(FONT_REG, 8)
        canvas.drawCentredString(PAGE_W / 2, 4 * mm, "AI Financial Report Generator")
        # Small brand mark left
        canvas.setFont(FONT_BOLD, 9)
        canvas.drawString(LEFT_M, 3.8 * mm, "BULL AI")
        # Right vertical banner (result update) on page 1 only
        if doc.page == 1:
            subtitle = self.report.header.report_subtitle or "Result Update"
            banner_h = 58 * mm
            banner_y = PAGE_H - 28 * mm - banner_h
            canvas.setFillColor(TEAL)
            canvas.rect(PAGE_W - 7.2 * mm, banner_y, 7.2 * mm, banner_h, fill=1, stroke=0)
            canvas.setFillColor(WHITE)
            canvas.setFont(FONT_BOLD, 8)
            canvas.saveState()
            canvas.translate(PAGE_W - 2.4 * mm, banner_y + 8 * mm)
            canvas.rotate(90)
            canvas.drawString(0, 0, subtitle[:42])
            canvas.restoreState()
        canvas.restoreState()

    def _styles(self) -> dict[str, ParagraphStyle]:
        return {
            "tag": ParagraphStyle(
                "tag", fontName=FONT_BOLD, fontSize=16, textColor=TEAL, leading=18, spaceAfter=1,
            ),
            "company": ParagraphStyle(
                "company", fontName=FONT_BOLD, fontSize=20, textColor=BLACK, leading=22, spaceAfter=1,
            ),
            "sector": ParagraphStyle(
                "sector", fontName=FONT_REG, fontSize=9, textColor=BLACK, leading=11, spaceAfter=2,
            ),
            "headline": ParagraphStyle(
                "headline", fontName=FONT_BOLD, fontSize=13, textColor=TEAL, leading=15, spaceAfter=4,
            ),
            "section": ParagraphStyle(
                "section", fontName=FONT_BOLD, fontSize=11, textColor=TEAL, leading=13,
                spaceBefore=4, spaceAfter=3,
            ),
            "body": ParagraphStyle(
                "body", fontName=FONT_REG, fontSize=8.5, textColor=BLACK, leading=10.5,
                alignment=TA_JUSTIFY,
            ),
            "body_bold": ParagraphStyle(
                "body_bold", fontName=FONT_BOLD, fontSize=8.5, textColor=BLACK, leading=10.5,
                alignment=TA_JUSTIFY,
            ),
            "bullet": ParagraphStyle(
                "bullet", fontName=FONT_REG, fontSize=8.5, textColor=BLACK, leading=10.5,
                leftIndent=8, bulletIndent=0,
            ),
            "small": ParagraphStyle(
                "small", fontName=FONT_REG, fontSize=7.5, textColor=BLACK, leading=9,
            ),
            "tiny": ParagraphStyle(
                "tiny", fontName=FONT_REG, fontSize=6.5, textColor=MUTED, leading=8,
                alignment=TA_JUSTIFY,
            ),
            "cell": ParagraphStyle(
                "cell", fontName=FONT_REG, fontSize=7.5, textColor=BLACK, leading=9,
            ),
            "cell_b": ParagraphStyle(
                "cell_b", fontName=FONT_BOLD, fontSize=7.5, textColor=BLACK, leading=9,
            ),
            "th": ParagraphStyle(
                "th", fontName=FONT_BOLD, fontSize=7.5, textColor=WHITE, leading=9,
            ),
            "price": ParagraphStyle(
                "price", fontName=FONT_BOLD, fontSize=10, textColor=BLACK, leading=12,
                alignment=TA_RIGHT,
            ),
            "rating": ParagraphStyle(
                "rating", fontName=FONT_BOLD, fontSize=16, textColor=BLACK, leading=18,
                alignment=TA_CENTER,
            ),
            "brand": ParagraphStyle(
                "brand", fontName=FONT_BOLD, fontSize=14, textColor=TEAL, leading=16,
                alignment=TA_RIGHT,
            ),
            "tagline": ParagraphStyle(
                "tagline", fontName=FONT_REG, fontSize=5.5, textColor=MUTED, leading=7,
                alignment=TA_RIGHT,
            ),
        }

    # ------------------------------------------------------------------ page 1
    def _page1(self) -> list[Any]:
        story: list[Any] = [self._header_block(), Spacer(1, 3), self._key_changes_bar(), Spacer(1, 5)]

        left = self._left_column()
        right = self._right_column()
        grid = Table([[left, right]], colWidths=[LEFT_COL_W, RIGHT_COL_W + GAP])
        grid.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(grid)
        return story

    def _header_block(self) -> Table:
        h = self.report.header
        rating = _enum_val(h.rating) or "HOLD"
        date_str = h.report_date.strftime("%d %B, %Y").replace(" 0", " ")
        # ordinal-ish day like sample "29th July, 2025"
        day = h.report_date.day
        suf = "th" if 11 <= day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
        date_str = f"{day}{suf} {h.report_date.strftime('%B, %Y')}"

        left = [
            Paragraph("Retail Equity Research", self.styles["tag"]),
            Paragraph(h.company_name, self.styles["company"]),
            Paragraph(
                f"Sector:  {h.sector or '--'}",
                self.styles["sector"],
            ),
        ]

        rating_box = Table(
            [[Paragraph(rating, self.styles["rating"])]],
            colWidths=[42 * mm],
            rowHeights=[16 * mm],
        )
        rating_box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BAR_GREY),
            ("BOX", (0, 0), (-1, -1), 0.4, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ]))

        right = [
            Paragraph("BULL AI", self.styles["brand"]),
            Paragraph("AI EQUITY RESEARCH", self.styles["tagline"]),
            Spacer(1, 3),
            rating_box,
            Spacer(1, 2),
            Paragraph(date_str, ParagraphStyle(
                "dateR", fontName=FONT_REG, fontSize=8, textColor=BLACK, alignment=TA_CENTER,
            )),
        ]

        t = Table([[left, right]], colWidths=[CONTENT_W * 0.62, CONTENT_W * 0.38])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        return t

    def _key_changes_bar(self) -> Table:
        kc = self.report.key_changes
        pb = self.report.price_box
        ids = self.report.identifiers

        def chip(label: str, direction: Any) -> Paragraph:
            mark, color = _change_marker(direction)
            hx = "#%02x%02x%02x" % (
                int(color.red * 255),
                int(color.green * 255),
                int(color.blue * 255),
            )
            return Paragraph(
                f"<b>{label}</b> <font color='{hx}' size='10'>{mark}</font>",
                ParagraphStyle("chip", fontName=FONT_REG, fontSize=8, textColor=BLACK),
            )

        price_stack = [
            Paragraph(f"<b>Target</b>  Rs. {_fmt(pb.target_price)}", self.styles["price"]),
            Paragraph(f"<b>CMP</b>  Rs. {_fmt(pb.cmp)}", self.styles["price"]),
            Paragraph(
                f"<b>Return</b>  {_fmt(pb.return_pct, pct=True, signed=True)}",
                self.styles["price"],
            ),
        ]

        left_block = [
            [
                Paragraph("<b>Key Changes</b>", self.styles["cell_b"]),
                chip("Target", kc.target_change),
                chip("Rating", kc.rating_change),
                chip("Earnings", kc.earnings_change),
            ],
            [
                Paragraph("<b>Stock Type</b><br/>" + _fmt(_enum_val(ids.stock_type) or ids.stock_type), self.styles["small"]),
                Paragraph("<b>Bloomberg Code</b><br/>" + _fmt(ids.bloomberg_code), self.styles["small"]),
                Paragraph("<b>Sensex</b><br/>" + _fmt(ids.sensex_level), self.styles["small"]),
                Paragraph("<b>NSE Code</b><br/>" + _fmt(ids.nse_code), self.styles["small"]),
            ],
            [
                Paragraph("<b>BSE Code</b><br/>" + _fmt(ids.bse_code), self.styles["small"]),
                Paragraph("<b>Time Frame</b><br/>" + _fmt(ids.time_frame), self.styles["small"]),
                "",
                "",
            ],
        ]
        left_tbl = Table(left_block, colWidths=[38 * mm, 38 * mm, 32 * mm, 32 * mm])
        left_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BAR_GREY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("SPAN", (2, 2), (3, 2)),
        ]))

        right_tbl = Table([[p] for p in price_stack], colWidths=[45 * mm])
        right_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BAR_GREY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))

        wrap = Table([[left_tbl, right_tbl]], colWidths=[CONTENT_W - 45 * mm, 45 * mm])
        wrap.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BAR_GREY),
            ("BOX", (0, 0), (-1, -1), 0.4, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return wrap

    def _left_column(self) -> list[Any]:
        r = self.report
        parts: list[Any] = []
        date_str = r.header.report_date.strftime("%d-%b-%Y")
        parts.append(Paragraph(f"<b>Data as of:</b>  {date_str}", self.styles["small"]))
        parts.append(Spacer(1, 3))
        parts.append(SectionHeader("Company Data", LEFT_COL_W))
        parts.append(self._company_data_table())
        parts.append(Spacer(1, 4))
        parts.append(SectionHeader("Shareholding  (%)", LEFT_COL_W))
        parts.append(self._shareholding_table())
        parts.append(Spacer(1, 4))
        parts.append(SectionHeader("Price Performance", LEFT_COL_W))
        parts.append(self._price_perf_table())
        parts.append(Spacer(1, 3))
        # Always include a chart
        png = render_price_chart(r.price_chart, title="")
        parts.append(Image(io.BytesIO(png), width=LEFT_COL_W - 2, height=52))
        parts.append(Spacer(1, 4))
        parts.append(SectionHeader("Y.E March (cr)", LEFT_COL_W))
        parts.append(self._estimates_table())
        return parts

    def _right_column(self) -> list[Any]:
        r = self.report
        parts: list[Any] = []
        headline = r.header.report_subtitle or (
            (r.narrative.key_highlights_summary[0][:60] + "…")
            if r.narrative.key_highlights_summary
            else "Result update"
        )
        # Prefer a short outlook-derived headline if subtitle is just a period label
        if r.narrative.outlook_and_valuation and (
            not r.header.report_subtitle or "update" in (r.header.report_subtitle or "").lower()
        ):
            # keep subtitle as banner; use first sentence fragment only if no better headline stored
            pass
        # Use company-focused headline: first highlight shortened OR outlook first clause
        if r.narrative.key_highlights_summary:
            headline = r.narrative.key_highlights_summary[0]
            if len(headline) > 70:
                headline = headline[:67].rsplit(" ", 1)[0] + "…"

        parts.append(Paragraph(headline, self.styles["headline"]))

        # Grey narrative box (description + bullets) like sample
        box_bits: list[Any] = []
        if r.narrative.company_description:
            box_bits.append(Paragraph(r.narrative.company_description, self.styles["body_bold"]))
            box_bits.append(Spacer(1, 3))
        bullets = r.narrative.key_highlights_summary or ["No highlights available in source (--)."]
        for b in bullets:
            box_bits.append(Paragraph(f"• {b}", self.styles["bullet"]))
        box = Table([[box_bits]], colWidths=[RIGHT_COL_W])
        box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BOX_GREY),
            ("BOX", (0, 0), (-1, -1), 0.4, LINE),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        parts.append(box)
        parts.append(Spacer(1, 6))
        parts.append(Paragraph("Outlook &amp; Valuation", self.styles["section"]))
        outlook = r.narrative.outlook_and_valuation or "Outlook information was not available (--)."
        parts.append(Paragraph(outlook, self.styles["body"]))
        parts.append(Spacer(1, 6))
        parts.append(SectionHeader("Quarterly Financials Consolidated", RIGHT_COL_W))
        parts.append(self._quarterly_table(RIGHT_COL_W))
        return parts

    def _company_data_table(self) -> Table:
        c = self.report.company_data
        hi_lo = (
            f"{_fmt(c.week52_high)} - {_fmt(c.week52_low)}"
            if c.week52_high is not None or c.week52_low is not None
            else "--"
        )
        rows = [
            ("Market Cap (Rs.cr)", _fmt(c.market_cap_cr)),
            ("52 Week High — Low (Rs.)", hi_lo),
            ("Enterprise Value (Rs. cr)", _fmt(c.enterprise_value_cr)),
            ("Outstanding Shares (cr)", _fmt(c.outstanding_shares_cr)),
            ("Free Float (%)", _fmt(c.free_float_pct)),
            ("Dividend Yield (%)", _fmt(c.dividend_yield_pct)),
            ("6m average volume (cr)", _fmt(c.avg_volume_6m_cr)),
            ("Beta", _fmt(c.beta)),
            ("Face value (Rs.)", _fmt(c.face_value)),
        ]
        data = [[Paragraph(k, self.styles["cell"]), Paragraph(v, self.styles["cell"])] for k, v in rows]
        t = Table(data, colWidths=[LEFT_COL_W * 0.62, LEFT_COL_W * 0.38])
        style_cmds = [
            ("BOX", (0, 0), (-1, -1), 0.35, LINE),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for i in range(len(rows)):
            if i % 2 == 0:
                style_cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_GREY))
        t.setStyle(TableStyle(style_cmds))
        return t

    def _shareholding_table(self) -> Any:
        rows = self.report.shareholding
        if not rows:
            return Paragraph("Shareholding data unavailable (--).", self.styles["tiny"])
        data = [[
            Paragraph("Category", self.styles["th"]),
            Paragraph("Q-2", self.styles["th"]),
            Paragraph("Q-1", self.styles["th"]),
            Paragraph("Latest", self.styles["th"]),
        ]]
        for row in rows:
            data.append([
                Paragraph(row.category, self.styles["cell"]),
                Paragraph(_fmt(row.q_minus_2), self.styles["cell"]),
                Paragraph(_fmt(row.q_minus_1), self.styles["cell"]),
                Paragraph(_fmt(row.q_latest), self.styles["cell"]),
            ])
        t = Table(data, colWidths=[LEFT_COL_W * 0.40, LEFT_COL_W * 0.20, LEFT_COL_W * 0.20, LEFT_COL_W * 0.20])
        t.setStyle(self._teal_table_style(len(data)))
        return t

    def _price_perf_table(self) -> Any:
        rows = self.report.price_performance
        if not rows:
            return Paragraph("Price performance unavailable (--).", self.styles["tiny"])
        data = [[
            Paragraph("Metric", self.styles["th"]),
            Paragraph("3 Month", self.styles["th"]),
            Paragraph("6 Month", self.styles["th"]),
            Paragraph("1 Year", self.styles["th"]),
        ]]
        for row in rows:
            data.append([
                Paragraph(row.metric, self.styles["cell"]),
                Paragraph(_fmt(row.m3, pct=True), self.styles["cell"]),
                Paragraph(_fmt(row.m6, pct=True), self.styles["cell"]),
                Paragraph(_fmt(row.y1, pct=True), self.styles["cell"]),
            ])
        t = Table(data, colWidths=[LEFT_COL_W * 0.40, LEFT_COL_W * 0.20, LEFT_COL_W * 0.20, LEFT_COL_W * 0.20])
        t.setStyle(self._teal_table_style(len(data)))
        return t

    def _estimates_table(self) -> Any:
        rows = self.report.estimates_snapshot
        if not rows:
            return Paragraph("Estimates snapshot unavailable (--).", self.styles["tiny"])
        fy = rows[0].fy_labels or ["FY25A", "FY26E", "FY27E"]
        data = [[Paragraph("Metric", self.styles["th"]), *[Paragraph(x, self.styles["th"]) for x in fy]]]
        for row in rows:
            vals = list(row.values) + [None] * max(0, len(fy) - len(row.values))
            data.append([
                Paragraph(row.metric, self.styles["cell"]),
                *[Paragraph(_fmt(v), self.styles["cell"]) for v in vals[: len(fy)]],
            ])
        metric_w = LEFT_COL_W * 0.40
        other = (LEFT_COL_W - metric_w) / max(len(fy), 1)
        t = Table(data, colWidths=[metric_w] + [other] * len(fy))
        t.setStyle(self._teal_table_style(len(data)))
        return t

    def _quarterly_table(self, width: float) -> Any:
        rows = self.report.quarterly_financials
        if not rows:
            return Paragraph("Quarterly financials unavailable (--).", self.styles["tiny"])
        data = [[
            Paragraph("Rs.cr", self.styles["th"]),
            Paragraph("Latest Q", self.styles["th"]),
            Paragraph("YoY Q", self.styles["th"]),
            Paragraph("YoY %", self.styles["th"]),
            Paragraph("Prior Q", self.styles["th"]),
            Paragraph("QoQ %", self.styles["th"]),
        ]]
        for row in rows:
            data.append([
                Paragraph(row.metric, self.styles["cell"]),
                Paragraph(_fmt(row.latest_q), self.styles["cell"]),
                Paragraph(_fmt(row.yoy_q), self.styles["cell"]),
                Paragraph(_fmt(row.yoy_growth_pct, pct=True, signed=True), self.styles["cell"]),
                Paragraph(_fmt(row.prior_q), self.styles["cell"]),
                Paragraph(_fmt(row.qoq_growth_pct, pct=True, signed=True), self.styles["cell"]),
            ])
        col = width / 6
        t = Table(data, colWidths=[col] * 6)
        t.setStyle(self._teal_table_style(len(data), alt=TEAL_LIGHT))
        return t

    def _teal_table_style(self, n_rows: int, alt=ROW_GREY) -> TableStyle:  # noqa: ANN001
        cmds: list[tuple] = [
            ("BACKGROUND", (0, 0), (-1, 0), TEAL),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.35, LINE),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for i in range(1, n_rows):
            if i % 2 == 1:
                cmds.append(("BACKGROUND", (0, i), (-1, i), alt))
        return TableStyle(cmds)

    # ------------------------------------------------------------------ page 2
    def _page2(self) -> list[Any]:
        r = self.report
        story: list[Any] = [
            Paragraph(r.header.company_name, self.styles["company"]),
            HRFlowable(CONTENT_W),
            Spacer(1, 4),
            SectionHeader("Change in Estimates", CONTENT_W),
            self._estimate_changes_table(),
            Spacer(1, 8),
            Paragraph("Key highlights", self.styles["section"]),
        ]
        bullets = r.narrative.key_highlights_detailed or r.narrative.key_highlights_summary or [
            "Detailed highlights were not available (--)."
        ]
        for b in bullets:
            story.append(Paragraph(f"• {b}", self.styles["bullet"]))
        story.append(Spacer(1, 8))

        charts = list(r.trend_charts) or [
            TrendChart(title="Revenue", bar_label="Rs cr", line_label="YoY %", points=[]),
            TrendChart(title="EBITDA", bar_label="Rs cr", line_label="Margin %", points=[]),
            TrendChart(title="PAT", bar_label="Rs cr", line_label="YoY %", points=[]),
        ]
        imgs = []
        for chart in charts[:4]:
            png = render_trend_chart(chart)
            imgs.append(Image(io.BytesIO(png), width=CONTENT_W / 2 - 6, height=55 * mm))
        while len(imgs) % 2:
            imgs.append(Spacer(CONTENT_W / 2 - 6, 10))
        rows = [imgs[i : i + 2] for i in range(0, len(imgs), 2)]
        grid = Table(rows, colWidths=[CONTENT_W / 2, CONTENT_W / 2])
        grid.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(grid)
        return story

    def _estimate_changes_table(self) -> Any:
        rows = self.report.estimate_changes
        if not rows:
            return Paragraph("Estimate change table unavailable (--).", self.styles["tiny"])
        data = [[
            Paragraph("Year / Rs cr", self.styles["th"]),
            Paragraph("Old FY1", self.styles["th"]),
            Paragraph("Old FY2", self.styles["th"]),
            Paragraph("New FY1", self.styles["th"]),
            Paragraph("New FY2", self.styles["th"]),
            Paragraph("Chg FY1", self.styles["th"]),
            Paragraph("Chg FY2", self.styles["th"]),
        ]]
        for row in rows:
            data.append([
                Paragraph(row.metric, self.styles["cell"]),
                Paragraph(_fmt(row.old_fy1), self.styles["cell"]),
                Paragraph(_fmt(row.old_fy2), self.styles["cell"]),
                Paragraph(_fmt(row.new_fy1), self.styles["cell"]),
                Paragraph(_fmt(row.new_fy2), self.styles["cell"]),
                Paragraph(_fmt(row.change_pct_fy1, pct=True, signed=True), self.styles["cell"]),
                Paragraph(_fmt(row.change_pct_fy2, pct=True, signed=True), self.styles["cell"]),
            ])
        t = Table(data, colWidths=[CONTENT_W / 7] * 7)
        t.setStyle(self._teal_table_style(len(data)))
        return t

    # ------------------------------------------------------------------ page 3
    def _page3(self) -> list[Any]:
        r = self.report
        story: list[Any] = [
            Paragraph("Consolidated Financials", self.styles["company"]),
            HRFlowable(CONTENT_W),
            Spacer(1, 4),
        ]
        cf = r.consolidated_financials
        if cf is None:
            story.append(Paragraph("Consolidated financials unavailable (--).", self.styles["body"]))
            return story
        for title, series in [
            ("Profit & Loss", cf.profit_and_loss),
            ("Balance Sheet", cf.balance_sheet),
            ("Cashflow", cf.cashflow),
            ("Profitability & Return", cf.ratios_profitability),
            ("Working Capital & Liquidity", cf.ratios_working_capital),
            ("Turnover & Leverage", cf.ratios_turnover_leverage),
            ("Valuation", cf.ratios_valuation),
        ]:
            story.append(SectionHeader(title, CONTENT_W))
            story.append(self._fy_table(series))
            story.append(Spacer(1, 4))
        return story

    def _fy_table(self, series) -> Any:  # noqa: ANN001
        if not series or not series.fy_labels:
            return Paragraph("Data unavailable (--).", self.styles["tiny"])
        labels = series.fy_labels
        data = [[Paragraph("Metric", self.styles["th"]), *[Paragraph(x, self.styles["th"]) for x in labels]]]
        for metric, values in (series.rows or {}).items():
            vals = list(values) + [None] * max(0, len(labels) - len(values))
            data.append([
                Paragraph(metric, self.styles["cell"]),
                *[Paragraph(_fmt(v), self.styles["cell"]) for v in vals[: len(labels)]],
            ])
        if len(data) == 1:
            return Paragraph("Data unavailable (--).", self.styles["tiny"])
        metric_w = 45 * mm
        other = (CONTENT_W - metric_w) / len(labels)
        t = Table(data, colWidths=[metric_w] + [other] * len(labels))
        t.setStyle(self._teal_table_style(len(data)))
        return t

    # ------------------------------------------------------------------ page 4
    def _page4(self) -> list[Any]:
        r = self.report
        story: list[Any] = [
            Paragraph("Recommendation Summary - (last 3 years)", self.styles["section"]),
        ]
        if r.recommendation_history:
            data = [[
                Paragraph("Dates", self.styles["th"]),
                Paragraph("Rating", self.styles["th"]),
                Paragraph("Target", self.styles["th"]),
            ]]
            for e in r.recommendation_history:
                data.append([
                    Paragraph(e.rec_date.strftime("%d-%b-%y"), self.styles["cell"]),
                    Paragraph(_enum_val(e.rating), self.styles["cell"]),
                    Paragraph(_fmt(e.target), self.styles["cell"]),
                ])
            t = Table(data, colWidths=[40 * mm, 40 * mm, 40 * mm])
            t.setStyle(self._teal_table_style(len(data)))
            story.append(t)
        else:
            story.append(Paragraph("Recommendation history unavailable (--).", self.styles["tiny"]))

        story.append(Spacer(1, 8))
        story.append(Paragraph("Investment Rating Criteria", self.styles["section"]))
        data = [
            [
                Paragraph("Ratings", self.styles["th"]),
                Paragraph("Large caps", self.styles["th"]),
                Paragraph("Midcaps", self.styles["th"]),
                Paragraph("Small Caps", self.styles["th"]),
            ],
            ["Buy", "Upside is above 10%", "Upside is above 15%", "Upside is above 20%"],
            ["Accumulate", "—", "Upside is between 10%-15%", "Upside is between 10%-20%"],
            ["Hold", "Upside is between 0% - 10%", "Upside is between 0%-10%", "Upside is between 0%-10%"],
            ["Reduce/sell", "Downside is more than 0%", "Downside is more than 0%", "Downside is more than 0%"],
        ]
        # convert plain rows
        for i in range(1, len(data)):
            data[i] = [Paragraph(str(c), self.styles["cell"]) for c in data[i]]
        t = Table(data, colWidths=[30 * mm, 50 * mm, 55 * mm, 55 * mm])
        t.setStyle(self._teal_table_style(len(data)))
        story.append(t)

        story.append(Spacer(1, 10))
        story.append(Paragraph("DISCLAIMER &amp; DISCLOSURES", self.styles["section"]))
        analyst = r.analyst.analyst_name if r.analyst else "Research Desk"
        firm = r.analyst.firm_name if r.analyst else "Bull AI Research"
        story.append(Paragraph(
            f"Certification: I, {analyst}, author of this Report, hereby certify that all the views "
            f"expressed in this research report reflect our personal views about any or all of the subject "
            f"issuer or securities. This report has been prepared by the Research Team of {firm}. "
            "Investment in securities market are subject to market risks. Read all the related documents "
            "carefully before investing.",
            self.styles["tiny"],
        ))
        story.append(Spacer(1, 6))
        story.append(Paragraph(
            "Symbols definition: <font color='#00B050'>▲ Upgrade</font> &nbsp; "
            "■ No Change &nbsp; "
            "<font color='#FF6600'>▼ Downgrade</font>",
            self.styles["small"],
        ))
        return story


def build_pdf(report: ResearchReport) -> bytes:
    return PDFBuilder(report).build()
