import re
from typing import Optional

from googleapiclient.discovery import build

from app.auth.google import get_valid_credentials


def _docs_service():
    creds = get_valid_credentials()
    return build("docs", "v1", credentials=creds)


def _extract_doc_id(url_or_id: str) -> str:
    m = re.search(r"/d/([A-Za-z0-9_-]+)", url_or_id)
    return m.group(1) if m else url_or_id


def _iter_tabs(tabs: list):
    for tab in tabs:
        yield tab
        yield from _iter_tabs(tab.get("childTabs", []))


def _extract_text(content: list) -> list[str]:
    out = []
    for item in content:
        if "paragraph" in item:
            for el in item["paragraph"].get("elements", []):
                if "textRun" in el:
                    out.append(el["textRun"]["content"])
                elif "person" in el:
                    out.append(el["person"]["personProperties"]["name"])
                elif "dateElement" in el:
                    out.append(el["dateElement"]["dateElementProperties"]["displayText"])
                elif "richLink" in el:
                    out.append(el["richLink"]["richLinkProperties"].get("title", ""))
        elif "table" in item:
            for row in item["table"].get("tableRows", []):
                for cell in row.get("tableCells", []):
                    out.extend(_extract_text(cell.get("content", [])))
    return out


def _build_alias_map(lines: list[str]) -> dict[str, str]:
    """Extract speaker names from leading 'Name:' prefixes and assign short aliases."""
    names = list(dict.fromkeys(
        m.group(1) for line in lines
        if (m := re.match(r"([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)+):", line))
    ))
    used: dict[str, str] = {}

    def mk_alias(name: str) -> str:
        parts = re.findall(r"[A-Za-z]+", name)
        base = "".join(p[0].upper() for p in parts[:2]) or "SP"
        code, width = base, 3
        while code in used and used[code] != name:
            code = "".join(p[0].upper() for p in parts[:width]) or f"{base}{width}"
            width += 1
        used[code] = name
        return code

    return {name: mk_alias(name) for name in names}


def download_transcript(url_or_id: str, tab_title: str = "Transcript") -> tuple[str, dict[str, str]]:
    """
    Download a Google Doc transcript tab.
    Returns (transcript_text, alias_map).
    alias_map: {alias -> full_name}
    """
    doc_id = _extract_doc_id(url_or_id)
    service = _docs_service()
    doc = service.documents().get(
        documentId=doc_id, includeTabsContent=True
    ).execute()

    tabs = list(_iter_tabs(doc.get("tabs", [])))
    tab = next(
        (t for t in tabs if t.get("tabProperties", {}).get("title", "").lower() == tab_title.lower()),
        None
    )
    if not tab:
        raise ValueError(f"Tab '{tab_title}' not found in document. Available: "
                         + str([t.get("tabProperties", {}).get("title") for t in tabs]))

    raw_lines = "".join(
        _extract_text(tab["documentTab"]["body"]["content"])
    ).replace("", "\n").splitlines()

    alias_map = _build_alias_map(raw_lines)
    # alias_map is {full_name -> alias}; rewrite leading speaker prefixes
    rewritten = []
    for line in raw_lines:
        rewritten_line = line
        for name, alias in alias_map.items():
            if line.startswith(f"{name}:"):
                rewritten_line = f"{alias}:{line[len(name)+1:]}"
                break
        rewritten.append(rewritten_line)

    # Build header
    header = ["Aliases:"] + [f"{alias} = {name}" for name, alias in alias_map.items()] + [""]
    transcript_text = "\n".join(header + rewritten)

    # Invert map for output: alias -> full_name
    inverted = {alias: name for name, alias in alias_map.items()}
    return transcript_text, inverted


def parse_local_transcript(text: str) -> tuple[str, dict[str, str]]:
    """
    Parse a locally uploaded transcript file.
    If it already has an Aliases: header, extract it.
    Otherwise return text as-is with an empty alias map.
    """
    lines = text.splitlines()
    alias_map: dict[str, str] = {}
    if lines and lines[0].strip() == "Aliases:":
        i = 1
        while i < len(lines) and lines[i].strip():
            m = re.match(r"(\w+)\s*=\s*(.+)", lines[i])
            if m:
                alias_map[m.group(1).strip()] = m.group(2).strip()
            i += 1
    return text, alias_map
