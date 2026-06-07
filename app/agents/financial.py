from pydantic_ai import Agent
from pydantic_ai.models.gemini import GeminiModel
from pydantic_ai.providers.google_gla import GoogleGLAProvider

from app.config import settings
from app.models.transcript import FinancialScanResult

_model = GeminiModel("gemini-2.0-flash", provider=GoogleGLAProvider(api_key=settings.gemini_api_key))

_SYSTEM = """
You are a financial sensitivity scanner for meeting transcripts.

Scan the transcript for financially sensitive content. Look for:
- Specific monetary values: prices, project quotes, budgets, revenue figures
- Rates and percentages tied to payments: billing rates, penalty clauses, discount terms
- Compensation, salary, or contractor fee discussion
- Procurement terms, contract values, or SLA financial penalties

For each finding, record the approximate timestamp (if present in the transcript),
a short verbatim excerpt, and the category.

If nothing sensitive is found, set has_sensitive_content to false and return an empty findings list.
""".strip()

financial_agent = Agent(
    model=_model,
    result_type=FinancialScanResult,
    system_prompt=_SYSTEM,
)


async def scan_financial(transcript: str) -> FinancialScanResult:
    result = await financial_agent.run(transcript)
    return result.data
