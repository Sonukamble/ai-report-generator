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


EXAMPLES = [
    ("ICICI Bank", ROOT / "samples" / "ICICI_Q2FY26.pdf"),
    ("Pondy Oxides and Chemicals Limited", ROOT / "samples" / "POCL_Q2FY26.pdf"),
    ("Pondy Oxides and Chemicals Limited", ROOT / "samples" / "POCL_Q2FY26_metrics.csv"),
]


def main() -> None:
    out_dir = ROOT / "examples"
    out_dir.mkdir(parents=True, exist_ok=True)
    service = ReportService()
    print(f"Extractor mode: {service.mode}")

    for company, path in EXAMPLES[:2]:
        if not path.exists():
            print(f"SKIP missing file: {path}")
            continue
        content = path.read_bytes()
        pdf_bytes, report = service.generate(company, path.name, content)
        out_name = safe_filename(company)
        out_path = out_dir / out_name
        out_path.write_bytes(pdf_bytes)
        print(f"Wrote {out_path} ({len(pdf_bytes)} bytes) rating={report.header.rating}")

    # Also exercise CSV path into examples/
    csv_path = ROOT / "samples" / "POCL_Q2FY26_metrics.csv"
    if csv_path.exists():
        pdf_bytes, _ = service.generate(
            "Pondy Oxides and Chemicals Limited",
            csv_path.name,
            csv_path.read_bytes(),
        )
        csv_out = out_dir / "POCL_from_CSV_research_report.pdf"
        csv_out.write_bytes(pdf_bytes)
        print(f"Wrote {csv_out} ({len(pdf_bytes)} bytes) [CSV input demo]")


if __name__ == "__main__":
    main()
