import re
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.agents.writer import write_mom
from app.models.mom import MOMDocument, TodoItem
from app.routers.transcripts import get_session, get_extraction

router = APIRouter()


class GenerateMOMRequest(BaseModel):
    transcript_id: str
    confirmed: bool = True          # user confirmed the preview
    redact_financial: bool = False  # user opted to redact financial content


@router.post("/generate")
async def generate_mom(req: GenerateMOMRequest) -> MOMDocument:
    if not req.confirmed:
        raise HTTPException(status_code=400, detail="Preview must be confirmed before generating MOM")

    meta = get_session(req.transcript_id)
    extraction = get_extraction(req.transcript_id)

    title = (
        meta.email_subject
        or meta.gdoc_url
        or meta.filename.replace("-transcript.txt", "").replace("-", " ").title()
    )

    markdown = await write_mom(
        extraction=extraction,
        alias_map=meta.alias_map,
        meeting_title=title,
        email_id=meta.email_id,
        email_subject=meta.email_subject,
        email_date=meta.email_date,
    )

    mom_filename = meta.filename.replace("-transcript.txt", "-mom.md")
    mom_path = settings.output_path / mom_filename
    mom_path.write_text(markdown)

    todos = _parse_todos(markdown)

    return MOMDocument(
        filename=mom_filename,
        content=markdown,
        todos=todos,
        source_email_id=meta.email_id,
        source_email_subject=meta.email_subject,
        source_email_date=meta.email_date,
    )


@router.get("")
async def list_moms():
    files = sorted(settings.output_path.glob("*-mom.md"), reverse=True)
    return [{"filename": f.name} for f in files]


@router.get("/{filename}")
async def get_mom(filename: str):
    path = settings.output_path / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"{filename} not found")
    content = path.read_text()
    todos = _parse_todos(content)
    return MOMDocument(filename=filename, content=content, todos=todos)


def _parse_todos(markdown: str) -> list[TodoItem]:
    """Extract todo items from ## Todos section."""
    todos = []
    in_todos = False
    for line in markdown.splitlines():
        if re.match(r"^##\s+Todos", line, re.IGNORECASE):
            in_todos = True
            continue
        if in_todos and line.startswith("##"):
            break
        if in_todos and line.startswith("- [ ]"):
            parts = line[5:].split("|")
            task = parts[0].strip()
            author = None
            deadline = None
            for part in parts[1:]:
                part = part.strip()
                if part.startswith("author:"):
                    author = part[7:].strip()
                elif part.startswith("deadline:"):
                    deadline = part[9:].strip()
            todos.append(TodoItem(task=task, author=author, deadline=deadline))
    return todos
