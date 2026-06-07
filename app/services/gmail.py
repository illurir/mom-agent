import base64
import re
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Optional

from googleapiclient.discovery import build

from app.auth.google import get_valid_credentials
from app.config import settings


_NOISE = {"the", "a", "an", "and", "for", "of", "in", "on", "transcript", "meet", "google"}

GMAIL_SEARCH_QUERY = (
    "(from:gemini-notes@google.com OR "
    "from:meet-recordings-noreply@google.com OR "
    'subject:"Meeting notes")'
)


def _gmail_service():
    creds = get_valid_credentials()
    return build("gmail", "v1", credentials=creds)


def _slug_words(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - _NOISE


def _title_from_subject(subject: str) -> str:
    m = re.search(r'Notes:\s*"([^"]+)"', subject, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    for pat in [
        r"(?:gemini notes for|transcript for|recording and transcript:?)\s+(.+)",
        r"(.+?)\s+(?:transcript|gemini notes)",
    ]:
        m = re.search(pat, subject, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return subject


def scan_existing_moms() -> list[tuple]:
    """Return [(yyyymmdd, slug_word_set, source_email_id)] from existing MOM files."""
    results = []
    for f in settings.output_path.glob("*-mom.md"):
        m = re.match(r"(\d{8})", f.name)
        if not m:
            continue
        email_id = None
        try:
            for ln in f.read_text().splitlines()[:20]:
                em = re.match(r"source_email_id:\s*(\S+)", ln)
                if em:
                    email_id = em.group(1)
                    break
        except OSError:
            pass
        results.append((m.group(1), _slug_words(f.stem), email_id))
    return results


def _already_done(moms, msg_id: str, date_str: str, title: str) -> bool:
    try:
        yyyymmdd = parsedate_to_datetime(date_str).strftime("%Y%m%d")
    except Exception:
        yyyymmdd = None
    title_words = _slug_words(title)
    for (mom_date, mom_words, mom_email_id) in moms:
        if mom_email_id and mom_email_id == msg_id:
            return True
        if yyyymmdd and mom_date == yyyymmdd and title_words & mom_words:
            return True
    return False


def list_transcript_emails(days: int, bypass_dedup: bool = False) -> list[dict]:
    """Search Gmail and return unprocessed transcript emails."""
    days = min(days, settings.max_lookback_days)
    service = _gmail_service()
    query = f"{GMAIL_SEARCH_QUERY} newer_than:{days}d"
    resp = service.users().messages().list(
        userId="me", q=query, maxResults=20
    ).execute()
    messages = resp.get("messages", [])
    moms = scan_existing_moms()
    results = []
    for msg in messages:
        meta = service.users().messages().get(
            userId="me", id=msg["id"], format="metadata",
            metadataHeaders=["Subject", "Date"]
        ).execute()
        headers = {h["name"]: h["value"] for h in meta.get("payload", {}).get("headers", [])}
        subject = headers.get("Subject", "")
        date = headers.get("Date", "")
        title = _title_from_subject(subject)
        if not bypass_dedup and _already_done(moms, msg["id"], date, title):
            continue
        results.append({"id": msg["id"], "subject": subject, "date": date, "title": title})
    return results


def extract_gdoc_url(message_id: str) -> Optional[str]:
    """Extract the first Google Doc URL from a Gmail message body."""
    service = _gmail_service()
    msg = service.users().messages().get(
        userId="me", id=message_id, format="full"
    ).execute()

    def walk(part):
        b = part.get("body", {}).get("data", "")
        if b:
            yield base64.urlsafe_b64decode(b + "==").decode("utf-8", errors="replace")
        for p in part.get("parts", []):
            yield from walk(p)

    text = " ".join(walk(msg.get("payload", {})))
    urls = re.findall(
        r"https://docs\.google\.com/document/d/[A-Za-z0-9_-]+(?:/[^\s\"'>]*)?", text
    )
    return urls[0] if urls else None
