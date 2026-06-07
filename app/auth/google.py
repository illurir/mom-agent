import json
from pathlib import Path
from typing import Optional

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

from app.config import settings


def _token_path() -> Path:
    return Path(settings.token_file)


def _credentials_path() -> Path:
    return Path(settings.credentials_file)


def load_credentials() -> Optional[Credentials]:
    path = _token_path()
    if not path.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(path), settings.oauth_scopes)
    return creds


def save_credentials(creds: Credentials) -> None:
    _token_path().write_text(creds.to_json())


def get_valid_credentials() -> Optional[Credentials]:
    """Return valid credentials, refreshing if expired. None if not yet authorised."""
    creds = load_credentials()
    if not creds:
        return None
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        save_credentials(creds)
    if creds.valid:
        return creds
    return None


def run_oauth_flow() -> Credentials:
    """Open browser for OAuth consent and save token. Raises if credentials.json missing."""
    creds_path = _credentials_path()
    if not creds_path.exists():
        raise FileNotFoundError(
            f"{settings.credentials_file} not found. "
            "Download it from Google Cloud Console → Credentials → OAuth 2.0 Client IDs."
        )
    flow = InstalledAppFlow.from_client_secrets_file(
        str(creds_path), settings.oauth_scopes
    )
    creds = flow.run_local_server(port=0)
    save_credentials(creds)
    return creds


def is_authenticated() -> bool:
    creds = get_valid_credentials()
    return creds is not None and creds.valid
