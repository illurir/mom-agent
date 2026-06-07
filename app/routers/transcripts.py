import re
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Query
from pydantic import BaseModel

from app.auth.google import is_authenticated
from app.config import settings
from app.services import gmail as gmail_svc
from app.services import gdocs as gdocs_svc
from app.models.transcript import TranscriptMeta, PreviewResult, ExtractionResult
from app.agents.extraction import extract_meeting
from app.agents.financial import scan_financial
import app.session_store as store

router = APIRouter()


def _save_transcript(text: str, slug: str) -> Path:
    path = settings.output_path / f"{slug}-transcript.txt"
    path.write_text(text)
    return path


# ── List Gmail transcripts ────────────────────────────────────────────────────

@router.get("")
async def list_transcripts(
    days: int = Query(default=settings.default_lookback_days),
    bypass_dedup: bool = False,
):
    if not is_authenticated():
        return {"tier": 2, "message": "No Gmail access — use /transcripts/from-url or /transcripts/upload"}
    days = min(days, settings.max_lookback_days)
    emails = gmail_svc.list_transcript_emails(days, bypass_dedup)
    if not emails:
        return {"tier": 1, "emails": [], "message": "No unprocessed transcript emails found"}
    return {"tier": 1, "emails": emails}


# ── Tier 1: Download from Gmail email ────────────────────────────────────────

class FromEmailRequest(BaseModel):
    email_id: str
    subject: Optional[str] = None
    date: Optional[str] = None
    title: Optional[str] = None


@router.post("/from-email")
async def transcript_from_email(req: FromEmailRequest):
    if not is_authenticated():
        raise HTTPException(status_code=403, detail="Gmail not authenticated")
    url = gmail_svc.extract_gdoc_url(req.email_id)
    if not url:
        raise HTTPException(status_code=404, detail="No Google Doc URL found in this email")
    try:
        text, alias_map = gdocs_svc.download_transcript(url)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    slug = _make_slug(req.title or req.subject or req.email_id, req.date)
    path = _save_transcript(text, slug)
    meta = TranscriptMeta(
        id=slug,
        source="gmail",
        email_id=req.email_id,
        email_subject=req.subject,
        email_date=req.date,
        gdoc_url=url,
        filename=path.name,
        alias_map=alias_map,
    )
    store.save(slug, meta)
    return {"transcript_id": slug, "filename": path.name, "alias_map": alias_map}


# ── Tier 2: Download from Google Doc URL ─────────────────────────────────────

class FromUrlRequest(BaseModel):
    url: str
    title: Optional[str] = None


@router.post("/from-url")
async def transcript_from_url(req: FromUrlRequest):
    if not is_authenticated():
        raise HTTPException(status_code=403, detail="Google OAuth not authenticated — run /auth/login first")
    try:
        text, alias_map = gdocs_svc.download_transcript(req.url)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    slug = _make_slug(req.title or req.url)
    path = _save_transcript(text, slug)
    meta = TranscriptMeta(
        id=slug,
        source="gdoc_url",
        gdoc_url=req.url,
        filename=path.name,
        alias_map=alias_map,
    )
    store.save(slug, meta)
    return {"transcript_id": slug, "filename": path.name, "alias_map": alias_map}


# ── Tier 3: Upload local file ─────────────────────────────────────────────────

@router.post("/upload")
async def transcript_upload(file: UploadFile = File(...)):
    content = (await file.read()).decode("utf-8", errors="replace")
    text, alias_map = gdocs_svc.parse_local_transcript(content)
    slug = _make_slug(file.filename or "upload")
    path = _save_transcript(text, slug)
    meta = TranscriptMeta(
        id=slug,
        source="local_file",
        filename=path.name,
        alias_map=alias_map,
    )
    store.save(slug, meta)
    return {"transcript_id": slug, "filename": path.name, "alias_map": alias_map}


# ── Financial scan ────────────────────────────────────────────────────────────

@router.post("/{transcript_id}/scan")
async def financial_scan(transcript_id: str):
    meta = _get_session(transcript_id)
    text = (settings.output_path / meta.filename).read_text()
    result = await scan_financial(text)
    return result.model_dump()


# ── Preview ───────────────────────────────────────────────────────────────────

@router.get("/{transcript_id}/preview")
async def get_preview(transcript_id: str):
    meta = _get_session(transcript_id)
    text = (settings.output_path / meta.filename).read_text()
    extraction = await extract_meeting(text)
    financial = await scan_financial(text)

    preview = PreviewResult(
        acts=[{"title": a.title, "synopsis": a.summary[:120]} for a in extraction.acts],
        todos=[
            {"task": t.task, "owner": t.owner_evidence or "unknown"}
            for t in extraction.todos
        ],
        financial_scan=financial,
    )
    # Persist extraction for MOM generation step
    store.save(f"{transcript_id}:extraction", extraction)
    return preview.model_dump()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_slug(title: str, date: Optional[str] = None) -> str:
    from email.utils import parsedate_to_datetime
    import datetime
    try:
        yyyymmdd = parsedate_to_datetime(date).strftime("%Y%m%d") if date else None
    except Exception:
        yyyymmdd = None
    yyyymmdd = yyyymmdd or datetime.date.today().strftime("%Y%m%d")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    return f"{yyyymmdd}-{slug}"


def _get_session(transcript_id: str) -> TranscriptMeta:
    data = store.load(transcript_id)
    if not data:
        raise HTTPException(status_code=404, detail=f"Transcript session '{transcript_id}' not found")
    return TranscriptMeta(**data)


def get_session(transcript_id: str) -> TranscriptMeta:
    return _get_session(transcript_id)


def get_extraction(transcript_id: str) -> ExtractionResult:
    data = store.load(f"{transcript_id}:extraction")
    if not data:
        raise HTTPException(status_code=404, detail="No extraction found — call /preview first")
    return ExtractionResult(**data)
