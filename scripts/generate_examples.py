"""Generate example research PDFs from sample context documents."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from ai_report_generator.services.report_service import ReportService, safe_filename

SAMPLE_DIR = ROOT / "sample"
EXAMPLE_DIR = ROOT / "example"

EXAMPLES = [
    ("ICICI Bank", SAMPLE_DIR / "ICICI Q2FY26.pdf"),
    ("Pondy Oxides and Chemicals Limited", SAMPLE_DIR / "POCL Q2FY26.pdf"),
]


def main() -> None:
    EXAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    service = ReportService()
    print(f"Extractor mode: {service.mode}")

    for company, path in EXAMPLES:
        if not path.exists():
            print(f"SKIP missing file: {path}")
            continue
        content = path.read_bytes()
        pdf_bytes, report = service.generate(company, path.name, content)
        out_path = EXAMPLE_DIR / safe_filename(company).lower()
        # Keep short submission-friendly names as well
        if "icici" in company.lower():
            out_path = EXAMPLE_DIR / "icici_research_report.pdf"
        elif "pondy" in company.lower() or "pocl" in company.lower():
            out_path = EXAMPLE_DIR / "pocl_research_report.pdf"
        out_path.write_bytes(pdf_bytes)
        print(f"Wrote {out_path} ({len(pdf_bytes)} bytes) rating={report.header.rating}")


if __name__ == "__main__":
    main()
