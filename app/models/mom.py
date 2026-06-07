from pydantic import BaseModel
from typing import Optional


class TodoItem(BaseModel):
    task: str
    author: Optional[str] = None
    deadline: Optional[str] = None


class MOMDocument(BaseModel):
    filename: str
    content: str                    # full markdown string
    todos: list[TodoItem] = []      # parsed from ## Todos section
    source_email_id: Optional[str] = None
    source_email_subject: Optional[str] = None
    source_email_date: Optional[str] = None
