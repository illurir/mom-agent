from pydantic import BaseModel
from typing import Optional


class TranscriptMeta(BaseModel):
    id: str                          # local slug used as session key
    source: str                      # "gmail" | "gdoc_url" | "local_file"
    email_id: Optional[str] = None
    email_subject: Optional[str] = None
    email_date: Optional[str] = None
    gdoc_url: Optional[str] = None
    filename: str                    # saved .txt filename
    alias_map: dict[str, str] = {}   # alias -> full name


class Quote(BaseModel):
    text: str
    speaker: str
    timestamp: Optional[str] = None


class Act(BaseModel):
    title: str
    start_ts: Optional[str] = None
    end_ts: Optional[str] = None
    summary: str
    quotes: list[Quote] = []


class Decision(BaseModel):
    what: str
    why: str
    rejected_alternatives: list[str] = []


class TodoCandidate(BaseModel):
    task: str
    owner_evidence: Optional[str] = None
    deadline_evidence: Optional[str] = None


class ExtractionResult(BaseModel):
    acts: list[Act]
    decisions: list[Decision]
    todos: list[TodoCandidate]
    pressure_signals: list[str] = []


class FinancialFlag(BaseModel):
    timestamp: Optional[str] = None
    excerpt: str
    category: str  # e.g. "price", "rate", "compensation", "contract"


class FinancialScanResult(BaseModel):
    has_sensitive_content: bool
    findings: list[FinancialFlag] = []


class PreviewResult(BaseModel):
    acts: list[dict]   # [{title, synopsis}]
    todos: list[dict]  # [{task, owner}]
    financial_scan: FinancialScanResult
