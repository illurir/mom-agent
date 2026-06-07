from typing import Optional

from pydantic_ai import Agent
from pydantic_ai.models.gemini import GeminiModel
from pydantic_ai.providers.google_gla import GoogleGLAProvider

from app.config import settings
from app.models.transcript import ExtractionResult

_model = GeminiModel("gemini-2.0-flash", provider=GoogleGLAProvider(api_key=settings.gemini_api_key))

_SYSTEM = """
You are a meeting scribe writing a durable Minutes of Meeting (MOM) document in Markdown.

Given the meeting metadata, extraction results, and alias map, write the full MOM.

Structure to follow EXACTLY:

```
---
source_email_id: <value or omit if not from Gmail>
source_email_subject: <value or omit>
source_email_date: <value or omit>
---

# <Meeting Title>

## Participants
**<ALIAS>** — <Full Name>
(one line per participant, derived from alias map)

## Act I - <title> (~<start> - ~<end>)
<Narrative prose — substantial, not bullet points>

> *"<exact quote>"*
> — <ALIAS> _(~<timestamp>)_

## Act II ...
(as many acts as the meeting requires)

## Todos
- [ ] <task description> | author: <Owner Name> | deadline: <YYYY-MM-DD>
(one line per todo — no tables, no grouping)
```

Rules:
- Every act header MUST include the time range.
- All quoted speech on its own blockquote line — NEVER inline within a sentence.
- Blockquote format: `> *"quote"*` then `> — ALIAS _(~timestamp)_` on the next line.
- Do NOT fabricate owners or deadlines. If evidence is missing, omit the field.
- Preserve disagreement, urgency, and friction — do not sanitise.
- Preserve the "why" behind every key decision, not just the "what".
- Write substantial narrative prose per act — this is a durable artifact, not a gist.
- Return ONLY the raw Markdown. No preamble, no explanation.
""".strip()

writer_agent = Agent(
    model=_model,
    result_type=str,
    system_prompt=_SYSTEM,
)


async def write_mom(
    extraction: ExtractionResult,
    alias_map: dict[str, str],
    meeting_title: str,
    email_id: Optional[str] = None,
    email_subject: Optional[str] = None,
    email_date: Optional[str] = None,
) -> str:
    prompt = f"""
Meeting title: {meeting_title}
Email ID: {email_id or 'N/A'}
Email subject: {email_subject or 'N/A'}
Email date: {email_date or 'N/A'}

Alias map (alias -> full name):
{chr(10).join(f"  {k} = {v}" for k, v in alias_map.items()) or "  (none)"}

Extraction results:
{extraction.model_dump_json(indent=2)}
""".strip()

    result = await writer_agent.run(prompt)
    return result.data
