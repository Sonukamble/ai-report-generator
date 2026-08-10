# AI Financial Report Generator

Repo: [https://github.com/Sonukamble/ai-report-generator](https://github.com/Sonukamble/ai-report-generator)

Minimal web app that takes a company’s financial context document (PDF / CSV / TXT) and generates a downloadable **equity research PDF** in a Geojit-style layout (sections, tables, narratives, charts).

The **subject company is dynamic** (from your upload). Branding on the report is **Bull AI Research** — Geojit is used only as the layout reference.

---

## Tech used

| Layer | Technology |
|-------|------------|
| Web API / UI | FastAPI + Jinja2 (HTML form) |
| Config | pydantic-settings + `.env` |
| Document parsing | PyMuPDF (PDF), pandas (CSV), plain text (TXT) |
| AI extraction | Google Gemini (`google-genai`) → structured JSON |
| Offline fallback | Heuristic extractor (when no API key) |
| Charts | Matplotlib |
| PDF generation | ReportLab (4-page research layout) |
| Schema / fields | Pydantic models |

---

## Where template fields are defined

All fillable report fields are defined here:

**[`src/ai_report_generator/schemas/report.py`](src/ai_report_generator/schemas/report.py)**

- Top-level model: `ResearchReport`
- Includes: header, rating/price box, company data, shareholding, estimates, quarterly financials, narratives, trend charts, consolidated financials, recommendation history

PDF layout (how those fields are rendered) is in:

**[`src/ai_report_generator/services/pdf_builder.py`](src/ai_report_generator/services/pdf_builder.py)**

Layout reference sample: [`Eternal-Geojit.pdf`](Eternal-Geojit.pdf)

---

## How to run

### 1) Prerequisites

- Python **3.13+**
- [`uv`](https://github.com/astral-sh/uv) package manager
- A Google **Gemini API key** (recommended)

### 2) Install

```bash
git clone https://github.com/Sonukamble/ai-report-generator.git
cd ai-report-generator
uv sync
```

### 3) Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set:

```env
GEMINI_API_KEY=your_real_gemini_api_key
GEMINI_MODEL=gemini-flash-lite-latest
PORT=8000
```

> If `GEMINI_API_KEY` is missing, the app still runs using an offline heuristic extractor (weaker field fill).

### 4) Start the app

```bash
uv run python -m ai_report_generator.main
```

Open: [http://127.0.0.1:8000](http://127.0.0.1:8000)

### 5) Generate a report (UI)

1. Enter **company name** (prefer full name, e.g. `JSW Energy Limited`)
2. Upload a context file: **PDF**, **CSV**, or **TXT**
3. Click **Generate & Download PDF**

---

## Example outputs (for submission)

| Folder | Contents |
|--------|----------|
| [`sample/`](sample/) | Input test docs (`ICICI Q2FY26.pdf`, `POCL Q2FY26.pdf`) |
| [`example/`](example/) | Generated research PDFs (`icici_research_report.pdf`, `pocl_research_report.pdf`) |

To regenerate examples:

```bash
uv run python scripts/generate_examples.py
```

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Upload UI |
| `POST` | `/generate` | `company_name` + `file` → PDF download |
| `GET` | `/health` | Health check |

---

## Acceptance notes

- Template follows Geojit sample **section order / layout** (not Geojit company branding)
- Populates financial tables, metrics, narratives, and at least one chart when data exists
- Supports **PDF + CSV/TXT**
- Missing fields render as `--`
- One-click PDF download from the UI
