import json
import uuid
from pathlib import Path
import shutil
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, RedirectResponse

# If you have your round1a/round1b modules:
# from .processor import analyze_pdf_file
# from .round1b import analyze_with_persona
# from .llm_client import generate_insights_from_sections
# from .tts_client import synthesize_text_to_speech

BASE = Path(__file__).resolve().parent
UPLOAD_DIR = BASE.parent / "uploads"
OUTPUT_DIR = BASE.parent / "output"
AUDIO_DIR = OUTPUT_DIR / "audio"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="DocuSense Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# Serve uploaded PDFs
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# Serve frontend static if present
static_dir = BASE / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

@app.get("/health")
async def health_check():
    return {"status": "ok", "message": "Backend is running"}

@app.get("/")
async def root():
    if static_dir.exists():
        return RedirectResponse(url="/index.html")
    return JSONResponse({"status": "ok", "message": "Backend running - no static frontend"})

# Background PDF analysis if needed
def precompute_for_pdf(pdf_path: str, doc_id: str):
    # Example: outline = analyze_pdf_file(pdf_path)
    outline = {"title": f"Doc {doc_id}", "sections": []}
    (OUTPUT_DIR / f"{doc_id}_outline.json").write_text(
        json.dumps(outline, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

@app.post("/api/upload-pdf")
async def upload_pdf(file: UploadFile = File(...), background: BackgroundTasks = None):
    doc_id = str(uuid.uuid4())
    target = UPLOAD_DIR / f"{doc_id}.pdf"
    with open(target, "wb") as f:
        shutil.copyfileobj(file.file, f)
    if background:
        background.add_task(precompute_for_pdf, str(target), doc_id)
    else:
        precompute_for_pdf(str(target), doc_id)
    return {"documentId": doc_id, "message": "uploaded"}

# Add other API endpoints here when integrating insights/tts
