from pydantic_ai import Agent
from pydantic_ai.models.gemini import GeminiModel
from pydantic_ai.providers.google_gla import GoogleGLAProvider

from app.config import settings
from app.models.transcript import ExtractionResult

_model = GeminiModel("gemini-2.0-flash", provider=GoogleGLAProvider(api_key=settings.gemini_api_key))

_SYSTEM = """
You are a meeting analyst. Given a raw meeting transcript, extract the full structure of the meeting.

Rules:
- Identify distinct acts (phases/topics) with approximate start and end timestamps.
- For each act, write a clear summary and extract any exact quotes worth preserving.
- Identify key decisions with the reason behind each and any rejected alternatives.
- Extract todo candidates only when the transcript clearly implies a task — include the exact
  owner evidence (who said they would do it) and deadline evidence (when they said it would be done).
  Do NOT invent owners or deadlines.
- Note any deadline pressure, urgency, or friction signals.
- Preserve disagreements and pushback — do not sanitise the conversation.
""".strip()

extraction_agent = Agent(
    model=_model,
    result_type=ExtractionResult,
    system_prompt=_SYSTEM,
)


async def extract_meeting(transcript: str) -> ExtractionResult:
    result = await extraction_agent.run(transcript)
    return result.data
