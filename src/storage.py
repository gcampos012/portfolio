"""
Camada de persistência unificada.

- Dentro de uma sessão Streamlit com credenciais GCP configuradas em
  st.secrets → lê e grava parquets no Google Drive.
- Fora desse contexto (scripts locais como validar.py, migrar_historico.py)
  → usa os arquivos parquet locais em data/.
"""
import io
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent.parent / "data"


# ---------------------------------------------------------------------------
# Detecção de contexto
# ---------------------------------------------------------------------------

def _in_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except Exception:
        return False


def _use_drive() -> bool:
    if not _in_streamlit():
        return False
    try:
        import streamlit as st
        return "gcp_service_account" in st.secrets
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Google Drive
# ---------------------------------------------------------------------------

def _drive_service():
    import streamlit as st
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]),
        scopes=["https://www.googleapis.com/auth/drive"],
    )
    return build("drive", "v3", credentials=creds)


def _folder_id() -> str:
    import streamlit as st
    return st.secrets["google_drive"]["folder_id"]


def _find_file_id(service, name: str) -> str | None:
    fid = _folder_id()
    q = f"name='{name}' and '{fid}' in parents and trashed=false"
    result = service.files().list(q=q, fields="files(id)").execute()
    files = result.get("files", [])
    return files[0]["id"] if files else None


def _drive_load(name: str, columns: list[str]) -> pd.DataFrame:
    from googleapiclient.http import MediaIoBaseDownload

    service = _drive_service()
    file_id = _find_file_id(service, name)
    if file_id is None:
        return pd.DataFrame(columns=columns)

    buf = io.BytesIO()
    request = service.files().get_media(fileId=file_id)
    downloader = MediaIoBaseDownload(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    buf.seek(0)
    return pd.read_parquet(buf)


def _drive_save(df: pd.DataFrame, name: str) -> None:
    from googleapiclient.http import MediaIoBaseUpload

    service = _drive_service()
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    buf.seek(0)

    media = MediaIoBaseUpload(buf, mimetype="application/octet-stream", resumable=False)
    file_id = _find_file_id(service, name)

    if file_id:
        service.files().update(fileId=file_id, media_body=media).execute()
    else:
        meta = {"name": name, "parents": [_folder_id()]}
        service.files().create(body=meta, media_body=media, fields="id").execute()


# ---------------------------------------------------------------------------
# Interface pública
# ---------------------------------------------------------------------------

def load_parquet(name: str, columns: list[str]) -> pd.DataFrame:
    if _use_drive():
        return _drive_load(name, columns)
    path = DATA_DIR / name
    if not path.exists():
        return pd.DataFrame(columns=columns)
    return pd.read_parquet(path)


def save_parquet(df: pd.DataFrame, name: str) -> None:
    if _use_drive():
        _drive_save(df, name)
    else:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(DATA_DIR / name, index=False)
