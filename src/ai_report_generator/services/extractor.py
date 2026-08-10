"""Gemini-based extraction of financial context into ResearchReport."""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import Any

from google import genai
from google.genai import types

from ai_report_generator.config import Settings, get_settings
from ai_report_generator.schemas.report import (
    AnalystInfo,
    KeyChanges,
    NarrativeContent,
    Rating,
    ReportHeader,
    ResearchReport,
)

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are an equity research analyst assistant for Bull AI Research.
Extract financial data from the uploaded company document and fill a retail equity
research report template (Geojit-style LAYOUT only — do NOT brand the report as Geojit).

Rules:
1. Return ONLY valid JSON matching the supplied schema. No markdown fences.
2. Use null for unknown numeric fields. Use empty lists/strings when missing.
3. Do NOT invent precise financial figures that are not supported by the document.
   Approximate only when the document clearly implies a value; otherwise null.
4. header.company_name MUST be the full official company name from the document
   (e.g. "JSW Energy Limited"), never a broker/brand name like Geojit.
5. Populate narrative sections: company_description, key_highlights_summary
   (3-6 short bullets), key_highlights_detailed (4-8 bullets), outlook_and_valuation.
6. Fill tables when data exists: estimates_snapshot, quarterly_financials,
   shareholding, price_performance, consolidated_financials (P&L/BS/CF/ratios),
   estimate_changes, trend_charts (with period points for bar/line series).
7. trend_charts should preferably include Revenue, EBITDA, PAT (and GOV if present).
8. Numbers should be in Rs crore where applicable (as in Indian equity research).
9. rating must be one of: BUY, ACCUMULATE, HOLD, REDUCE, SELL, Not rated/Neutral.
10. header.report_date should be ISO date (YYYY-MM-DD) when known, else today's date.
11. analyst.firm_name must be "Bull AI Research". Do not mention Geojit in any field.
12. If the document is an investor presentation (not a broker report), still map
    available KPIs into the template and write a coherent HOLD/BUY outlook
    based only on disclosed facts; leave missing broker fields null.
"""


class ExtractionError(RuntimeError):
    pass


def _resolve_company_name(ui_name: str, extracted_name: str | None) -> str:
    """Prefer a full official name from the document when UI input is incomplete."""
    ui = (ui_name or "").strip()
    extracted = (extracted_name or "").strip()

    def looks_incomplete(name: str) -> bool:
        if len(name) < 5:
            return True
        if name.lower() in {"test", "company", "demo", "sample", "1st", "tmp"}:
            return True
        # single token acronyms / tickers without "Ltd/Limited/Bank/..."
        if " " not in name and len(name) <= 12:
            return True
        return False

    if extracted and looks_incomplete(ui):
        return extracted
    if extracted and ui.lower() in extracted.lower() and len(extracted) > len(ui):
        return extracted
    return ui or extracted or "Company"


class GeminiExtractor:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.gemini_api_key:
            raise ExtractionError(
                "GEMINI_API_KEY is missing. Set it in .env (see .env.example)."
            )
        self.client = genai.Client(api_key=self.settings.gemini_api_key)

    def extract(self, company_name: str, document_text: str) -> ResearchReport:
        schema = ResearchReport.model_json_schema()
        prompt = (
            f"User-entered company label (may be short/incomplete): {company_name}\n"
            f"Today's date: {date.today().isoformat()}\n\n"
            "Prefer the full official company name found in the document for "
            "header.company_name (e.g. expand 'JSW' → 'JSW Energy Limited').\n\n"
            "Context document:\n"
            f"{document_text}\n\n"
            "JSON Schema (follow closely):\n"
            f"{json.dumps(schema)}\n"
        )

        try:
            response = self.client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
        except Exception as exc:  # noqa: BLE001
            raise ExtractionError(f"Gemini API call failed: {exc}") from exc

        raw = (response.text or "").strip()
        if not raw:
            raise ExtractionError("Gemini returned an empty response.")

        data = self._parse_json(raw)
        report = self._coerce_report(data, company_name)
        return report

    def _parse_json(self, raw: str) -> dict[str, Any]:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            try:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass

        raise ExtractionError("Could not parse Gemini JSON response.")

    def _coerce_report(self, data: dict[str, Any], company_name: str) -> ResearchReport:
        # Ensure required header skeleton exists before validation.
        header = data.get("header") if isinstance(data.get("header"), dict) else {}
        extracted_name = header.get("company_name") if isinstance(header.get("company_name"), str) else None
        resolved_name = _resolve_company_name(company_name, extracted_name)
        header["company_name"] = resolved_name
        header.setdefault("report_tag", "Retail Equity Research")
        header.setdefault("report_date", date.today().isoformat())
        if not header.get("rating"):
            header["rating"] = Rating.NOT_RATED.value
        data["header"] = header

        data.setdefault("key_changes", {})
        data.setdefault("price_box", {})
        data.setdefault("identifiers", {})
        data.setdefault("company_data", {})
        data.setdefault("narrative", {})
        data.setdefault("shareholding", [])
        data.setdefault("price_performance", [])
        data.setdefault("price_chart", [])
        data.setdefault("estimates_snapshot", [])
        data.setdefault("quarterly_financials", [])
        data.setdefault("trend_charts", [])
        data.setdefault("estimate_changes", [])
        data.setdefault("recommendation_history", [])
        data.setdefault("rating_criteria", [])

        try:
            report = ResearchReport.model_validate(data)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Strict validation failed (%s); building minimal report.", exc)
            report = self._minimal_report(resolved_name, data)

        report.header.company_name = resolved_name
        if report.analyst is None:
            report.analyst = AnalystInfo(analyst_name="Research Desk", firm_name="Bull AI Research")
        else:
            report.analyst.firm_name = "Bull AI Research"
        return report

    def _minimal_report(self, company_name: str, data: dict[str, Any]) -> ResearchReport:
        narrative_raw = data.get("narrative") if isinstance(data.get("narrative"), dict) else {}
        rating_raw = (data.get("header") or {}).get("rating") if isinstance(data.get("header"), dict) else None
        try:
            rating = Rating(rating_raw) if rating_raw else Rating.NOT_RATED
        except ValueError:
            rating = Rating.NOT_RATED

        return ResearchReport(
            header=ReportHeader(
                company_name=company_name,
                sector=(data.get("header") or {}).get("sector") if isinstance(data.get("header"), dict) else None,
                report_subtitle=(data.get("header") or {}).get("report_subtitle")
                if isinstance(data.get("header"), dict)
                else None,
                report_date=date.today(),
                rating=rating,
            ),
            key_changes=KeyChanges(),
            narrative=NarrativeContent(
                company_description=narrative_raw.get("company_description"),
                key_highlights_summary=list(narrative_raw.get("key_highlights_summary") or []),
                key_highlights_detailed=list(narrative_raw.get("key_highlights_detailed") or []),
                outlook_and_valuation=narrative_raw.get("outlook_and_valuation"),
            ),
            analyst=AnalystInfo(analyst_name="Research Desk", firm_name="Bull AI Research"),
        )
