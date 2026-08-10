from __future__ import annotations

from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ai_report_generator.config import get_settings
from ai_report_generator.services.document_parser import UnsupportedDocumentError
from ai_report_generator.services.extractor import ExtractionError
from ai_report_generator.services.report_service import ReportService, safe_filename

load_dotenv()

PACKAGE_DIR = Path(__file__).resolve().parent
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Automated AI-driven Geojit-style equity research report generator.",
)

app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(PACKAGE_DIR / "templates"))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"app_name": settings.app_name, "error": None, "company_name": ""},
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}


@app.post("/generate")
async def generate_report(
    request: Request,
    company_name: str = Form(...),
    file: UploadFile = File(...),
) -> Response:
    if not company_name.strip():
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "app_name": settings.app_name,
                "error": "Company name is required.",
                "company_name": company_name,
            },
            status_code=400,
        )

    content = await file.read()
    if not content:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "app_name": settings.app_name,
                "error": "Uploaded file is empty.",
                "company_name": company_name,
            },
            status_code=400,
        )

    try:
        service = ReportService(settings)
        pdf_bytes, _report = service.generate(
            company_name=company_name,
            filename=file.filename or "upload.bin",
            content=content,
        )
    except UnsupportedDocumentError as exc:
        return templates.TemplateResponse(
            request,
            "index.html",
            {"app_name": settings.app_name, "error": str(exc), "company_name": company_name},
            status_code=400,
        )
    except ExtractionError as exc:
        return templates.TemplateResponse(
            request,
            "index.html",
            {"app_name": settings.app_name, "error": str(exc), "company_name": company_name},
            status_code=502,
        )
    except Exception as exc:  # noqa: BLE001
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "app_name": settings.app_name,
                "error": f"Report generation failed: {exc}",
                "company_name": company_name,
            },
            status_code=500,
        )

    filename = safe_filename(company_name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def run() -> None:
    uvicorn.run(
        "ai_report_generator.main:app",
        host="127.0.0.1",
        port=settings.port,
        reload=settings.environment == "development",
    )


if __name__ == "__main__":
    run()
