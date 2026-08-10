"""Orchestrates parse → extract → PDF generation."""

from __future__ import annotations

import logging
import re

from ai_report_generator.config import Settings, get_settings
from ai_report_generator.schemas.report import ResearchReport
from ai_report_generator.services.document_parser import parse_upload
from ai_report_generator.services.extractor import GeminiExtractor
from ai_report_generator.services.heuristic_extractor import HeuristicExtractor
from ai_report_generator.services.pdf_builder import build_pdf

logger = logging.getLogger(__name__)


class ReportService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if self.settings.gemini_api_key:
            self.extractor: GeminiExtractor | HeuristicExtractor = GeminiExtractor(self.settings)
            self.mode = "gemini"
        else:
            logger.warning("GEMINI_API_KEY not set — using offline heuristic extractor.")
            self.extractor = HeuristicExtractor()
            self.mode = "heuristic"

    def generate(self, company_name: str, filename: str, content: bytes) -> tuple[bytes, ResearchReport]:
        text = parse_upload(filename, content, max_chars=self.settings.max_document_chars)
        report = self.extractor.extract(company_name=company_name.strip(), document_text=text)
        pdf_bytes = build_pdf(report)
        return pdf_bytes, report


def safe_filename(company_name: str) -> str:
    cleaned = re.sub(r"[^\w\-]+", "_", company_name.strip())
    cleaned = cleaned.strip("_") or "company"
    return f"{cleaned}_research_report.pdf"
