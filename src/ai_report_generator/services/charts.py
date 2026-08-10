"""Chart rendering helpers for Geojit-style research PDFs."""

from __future__ import annotations

import io
from typing import Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ai_report_generator.schemas.report import PriceChartPoint, TrendChart


def _fig_to_png_bytes(fig: plt.Figure) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def render_price_chart(points: list[PriceChartPoint], title: str = "Price Performance") -> bytes:
    fig, ax = plt.subplots(figsize=(4.2, 2.2))
    labels = [p.period_label for p in points] if points else ["—"]
    stock = [p.stock_indexed for p in points] if points else [None]
    bench = [p.benchmark_indexed for p in points] if points else [None]

    has_stock = any(v is not None for v in stock)
    has_bench = any(v is not None for v in bench)

    if has_stock:
        ax.plot(labels, [v if v is not None else float("nan") for v in stock], color="#079787", linewidth=1.6, label="Stock")
    if has_bench:
        ax.plot(labels, [v if v is not None else float("nan") for v in bench], color="#888888", linewidth=1.4, label="Sensex")

    if not has_stock and not has_bench:
        ax.text(0.5, 0.5, "Data unavailable", ha="center", va="center", transform=ax.transAxes, color="#888")
        ax.set_xticks([])
        ax.set_yticks([])

    ax.set_title(title, fontsize=9, pad=6)
    ax.tick_params(axis="x", labelrotation=45, labelsize=7)
    ax.tick_params(axis="y", labelsize=7)
    ax.grid(True, alpha=0.25)
    if has_stock or has_bench:
        ax.legend(fontsize=7, loc="best")
    fig.tight_layout()
    return _fig_to_png_bytes(fig)


def render_trend_chart(chart: TrendChart) -> bytes:
    fig, ax1 = plt.subplots(figsize=(3.4, 2.0))
    labels = [p.period_label for p in chart.points] if chart.points else ["—"]
    bars = [p.bar_value for p in chart.points] if chart.points else [None]
    lines = [p.line_value for p in chart.points] if chart.points else [None]

    has_bars = any(v is not None for v in bars)
    has_lines = any(v is not None for v in lines)

    x = range(len(labels))
    if has_bars:
        ax1.bar(x, [v if v is not None else 0 for v in bars], color="#079787", alpha=0.85, label=chart.bar_label)
        ax1.set_ylabel(chart.bar_label, fontsize=7, color="#079787")
    else:
        ax1.set_ylabel(chart.bar_label or "Value", fontsize=7)

    ax2: Optional[plt.Axes] = None
    if has_lines:
        ax2 = ax1.twinx()
        ax2.plot(
            x,
            [v if v is not None else float("nan") for v in lines],
            color="#FF6600",
            marker="o",
            markersize=3,
            linewidth=1.4,
            label=chart.line_label,
        )
        ax2.set_ylabel(chart.line_label, fontsize=7, color="#FF6600")
        ax2.tick_params(axis="y", labelsize=6)

    if not has_bars and not has_lines:
        ax1.text(0.5, 0.5, "Data unavailable", ha="center", va="center", transform=ax1.transAxes, color="#888")
        ax1.set_xticks([])
        ax1.set_yticks([])
    else:
        ax1.set_xticks(list(x))
        ax1.set_xticklabels(labels, rotation=45, ha="right", fontsize=6)
        ax1.tick_params(axis="y", labelsize=6)
        ax1.grid(True, axis="y", alpha=0.2)

    ax1.set_title(chart.title, fontsize=9, pad=4)
    fig.tight_layout()
    return _fig_to_png_bytes(fig)


def render_all_trend_charts(charts: list[TrendChart]) -> list[tuple[str, bytes]]:
    return [(c.title, render_trend_chart(c)) for c in charts]
