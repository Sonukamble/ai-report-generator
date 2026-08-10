# AI Financial Report Generator

Minimal web app that turns a company's financial context document into a
downloadable **Geojit-style** equity research PDF.

## Tech stack

| Layer | Choice |
|-------|--------|
| API / UI | FastAPI + Jinja2 HTML form |
| Schema (template fields) | Pydantic — [`src/ai_report_generator/schemas/report.py`](src/ai_report_generator/schemas/report.py) |
| Document parsing | PyMuPDF (PDF), pandas (CSV), plain text (TXT) |
| AI extraction | Google Gemini (`google-genai`) → `ResearchReport` JSON |
| Offline fallback | Heuristic extractor when `GEMINI_API_KEY` is unset |
| Charts | Matplotlib |
| PDF generation | ReportLab (4-page Geojit layout) |

## Where template fields are defined

All fillable report fields live in:

**[`src/ai_report_generator/schemas/report.py`](src/ai_report_generator/schemas/report.py)**

Top-level model: `ResearchReport` (header, price box, company data, shareholding,
estimates, quarterly financials, narratives, trend charts, consolidated financials,
recommendation history, disclosures metadata).

PDF layout mapping: [`src/ai_report_generator/services/pdf_builder.py`](src/ai_report_generator/services/pdf_builder.py)

## Setup

```bash
# From repo root
uv sync

# Configure Gemini
cp .env.example .env
# Edit .env and set:
# GEMINI_API_KEY=your_real_key
# GEMINI_MODEL=gemini-flash-lite-latest   # optional
```

## Run the web app

```bash
uv run python -m ai_report_generator.main
# open http://127.0.0.1:8000
```

UI inputs: **company name** + **file upload** (PDF / CSV / TXT).  
Output: one-click **Generate & Download PDF**.

## Generate example PDFs (submission samples)

Sample inputs are under [`samples/`](samples/):

- `ICICI_Q2FY26.pdf`
- `POCL_Q2FY26.pdf`
- `POCL_Q2FY26_metrics.csv` (CSV input demo)
- `ICICI_Q2FY26_highlights.txt` (TXT input demo)
- `Eternal-Geojit.pdf` (layout reference)

```bash
uv run python scripts/generate_examples.py
```

Outputs land in [`examples/`](examples/) (ICICI + POCL research PDFs).

## API

- `GET /` — upload UI
- `POST /generate` — multipart `company_name` + `file` → PDF download
- `GET /health` — health check

## Notes

- Missing values render as `--` in the PDF.
- At least one chart is always attempted (empty chart shows “Data unavailable”).
- With a Gemini key, extraction is richer (tables + narratives). Without it, the
  offline heuristic still produces a downloadable Geojit-structured PDF.
