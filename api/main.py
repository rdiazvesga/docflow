"""
API REST de DocFlow con FastAPI.

Endpoints:
  GET  /health                        — health check
  GET  /clients                       — lista clientes configurados
  POST /documents/upload              — sube y procesa un PDF
  GET  /documents/{client_id}         — lista documentos procesados
  GET  /documents/{client_id}/summary — métricas del cliente
  GET  /reports/{client_id}           — genera y descarga reporte Excel

Uso:
    uvicorn api.main:app --reload --port 8000
"""
import logging
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).parent.parent))
load_dotenv()

from settings import (
    CLIENTS_DIR, DB_URL, OPENAI_API_KEY,
    OPENAI_MODEL, UPLOAD_DIR,
)
from pipeline import DocFlowPipeline
from core.reporting.excel_reporter import ExcelReporter

logger = logging.getLogger(__name__)

app = FastAPI(
    title="DocFlow API",
    description=(
        "Extracción inteligente de documentos y generación de reportes. "
        "Configurable por cliente mediante config.yaml."
    ),
    version="1.0.0",
)

pipeline = DocFlowPipeline(
    clients_dir=CLIENTS_DIR,
    openai_api_key=OPENAI_API_KEY,
    db_url=DB_URL,
    openai_model=OPENAI_MODEL,
    output_dir=Path("outputs"),
)
reporter = ExcelReporter()


# ── Modelos de respuesta ────────────────────────────────────────────────

class ProcessingResponse(BaseModel):
    file_name:         str
    success:           bool
    document_id:       Optional[int]
    validation_status: str
    extracted_fields:  dict
    tokens_used:       int
    cost_usd:          float
    duration_ms:       float
    error:             Optional[str] = None


class SummaryResponse(BaseModel):
    client_id:      str
    total_docs:     int
    ok_docs:        int
    warning_docs:   int
    error_docs:     int
    total_tokens:   int
    total_cost_usd: float


# ── Endpoints ───────────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Health check del sistema."""
    return {"status": "ok", "service": "docflow", "version": "1.0.0"}


@app.get("/clients")
def list_clients():
    """Lista los clientes configurados."""
    clients = pipeline.config_loader.list_clients()
    result  = []
    for cid in clients:
        try:
            cfg = pipeline.config_loader.load(cid)
            result.append({
                "id":            cid,
                "name":          cfg.client.name,
                "document_type": cfg.client.document_type,
                "n_fields":      len(cfg.extraction.fields),
            })
        except Exception:
            result.append({"id": cid, "error": "Config inválida"})
    return {"clients": result}


@app.post("/documents/upload", response_model=ProcessingResponse)
async def upload_document(
    file:      UploadFile = File(...),
    client_id: str        = Query(..., description="ID del cliente (ej: demo)"),
):
    """
    Sube un PDF y lo procesa con el pipeline completo.
    Guarda resultado en PostgreSQL.
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400,
                            detail="Solo se aceptan archivos PDF")

    upload_path = UPLOAD_DIR / client_id
    upload_path.mkdir(parents=True, exist_ok=True)
    file_path = upload_path / file.filename

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    result = pipeline.process_file(file_path, client_id)

    return ProcessingResponse(
        file_name=result.file_name,
        success=result.success,
        document_id=result.document_id,
        validation_status=result.validation_status,
        extracted_fields=result.extracted_fields,
        tokens_used=result.tokens_used,
        cost_usd=result.cost_usd,
        duration_ms=result.duration_ms,
        error=result.error,
    )


@app.get("/documents/{client_id}")
def list_documents(
    client_id: str,
    limit:     int           = 50,
    status:    Optional[str] = None,
):
    """Lista documentos procesados de un cliente."""
    df = pipeline.db.get_extractions(client_id, limit=limit, status=status)
    if df.empty:
        return {"client_id": client_id, "documents": [], "total": 0}

    records = df.where(df.notna(), None).to_dict(orient="records")
    return {"client_id": client_id, "documents": records, "total": len(records)}


@app.get("/documents/{client_id}/summary", response_model=SummaryResponse)
def get_summary(client_id: str):
    """Resumen estadístico de un cliente."""
    summary = pipeline.db.get_summary(client_id)
    if not summary:
        raise HTTPException(
            status_code=404,
            detail=f"Sin datos para cliente '{client_id}'",
        )
    return SummaryResponse(client_id=client_id, **summary)


@app.get("/reports/{client_id}")
def generate_report(client_id: str, limit: int = 100):
    """Genera y descarga el reporte Excel del cliente."""
    try:
        config = pipeline.config_loader.load(client_id)
        df     = pipeline.db.get_extractions(client_id, limit=limit)

        if df.empty:
            raise ValueError(
                f"No hay documentos procesados para '{client_id}'"
            )

        records     = df.where(df.notna(), None).to_dict(orient="records")
        output_dir  = Path("outputs") / client_id
        report_path = reporter.generate(
            config=config,
            records=records,
            output_dir=output_dir,
        )

        return FileResponse(
            path=str(report_path),
            filename=report_path.name,
            media_type=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error generando reporte: {e}"
        )