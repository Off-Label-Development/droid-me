"""Google Drive upload utility for nano-droid spike results.

Uploads spike result files to the correct folders under the
``nano-droid-spikes`` root in the Off-Label Dev Google Drive account.

Authentication uses OAuth2 with the Off-Label Dev account.
On first run a browser window opens for the OAuth consent screen.
The resulting token is cached in ``.secrets/token.json`` and
auto-refreshed on subsequent runs.

Install dependencies::

    pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib

Credentials setup (one-time):

1. Go to https://console.cloud.google.com — select the Off-Label Dev project.
2. Enable the **Google Drive API**.
3. Create an **OAuth 2.0 Client ID** → Desktop app → download ``credentials.json``.
4. Place the file at ``.secrets/credentials.json`` (directory is gitignored).
5. Run this module for the first time; a browser window will open for consent.
   ``token.json`` is written automatically and reused on subsequent runs.

Gitignore entries required (already present or add to .gitignore)::

    .secrets/
"""

from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# drive.file scope: create/update files created or opened by this application.
# Note: this scope cannot access pre-existing Drive files not created by this app.
# If you need to upload into folders created outside this app, use the `drive`
# scope instead (requires broader OAuth consent).
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
CREDENTIALS_FILE = _PROJECT_ROOT / ".secrets" / "credentials.json"
TOKEN_FILE = _PROJECT_ROOT / ".secrets" / "token.json"

# Extension → MIME type map used when uploading files
_MIME_MAP: dict[str, str] = {
    ".json": "application/json",
    ".csv": "text/csv",
    ".md": "text/markdown",
    ".txt": "text/plain",
}


# ── Auth ──────────────────────────────────────────────────────────


def get_drive_service():
    """Authenticate and return a Google Drive API service instance.

    Uses cached OAuth2 token when available; prompts the user via browser
    on first run or when the token cannot be refreshed.

    Returns:
        Authenticated ``googleapiclient.discovery.Resource`` for Drive v3.

    Raises:
        FileNotFoundError: If ``credentials.json`` is missing.
    """
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"credentials.json not found at {CREDENTIALS_FILE}. "
            "See the module docstring for setup instructions."
        )

    creds: Optional[Credentials] = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE), SCOPES
            )
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return build("drive", "v3", credentials=creds)


# ── Folder helpers ────────────────────────────────────────────────


def get_or_create_folder(
    service,
    name: str,
    parent_id: Optional[str] = None,
) -> str:
    """Return the Drive folder ID, creating the folder if it does not exist.

    Args:
        service:   Authenticated Drive service resource.
        name:      Folder display name.
        parent_id: Parent folder ID. ``None`` places the folder in My Drive root.

    Returns:
        Folder ID string.
    """
    # Escape single quotes in name to prevent query string injection
    escaped_name = name.replace("'", "\\'")
    query = (
        f"name='{escaped_name}' and mimeType='application/vnd.google-apps.folder' "
        "and trashed=false"
    )
    if parent_id:
        query += f" and '{parent_id}' in parents"

    results = service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get("files", [])
    if files:
        return files[0]["id"]

    metadata: dict = {
        "name": name,
        "mimeType": "application/vnd.google-apps.folder",
    }
    if parent_id:
        metadata["parents"] = [parent_id]

    folder = service.files().create(body=metadata, fields="id").execute()
    return folder["id"]


# ── File upload ───────────────────────────────────────────────────


def upload_file(service, local_path: Path, folder_id: str) -> str:
    """Upload a local file to a Drive folder.

    Args:
        service:   Authenticated Drive service resource.
        local_path: Path to the local file.
        folder_id:  Drive folder ID to upload into.

    Returns:
        Drive file ID of the uploaded file.
    """
    mime = _MIME_MAP.get(local_path.suffix, "application/octet-stream")
    metadata = {"name": local_path.name, "parents": [folder_id]}
    media = MediaFileUpload(str(local_path), mimetype=mime)
    file = (
        service.files()
        .create(body=metadata, media_body=media, fields="id")
        .execute()
    )
    print(f"  Uploaded {local_path.name} → Drive file ID: {file['id']}")
    return file["id"]


# ── High-level upload helpers ─────────────────────────────────────


def upload_spike3_results(results_dir: Path) -> None:
    """Upload all Spike 3 result files to ``nano-droid-spikes/spike3_hf_eval/``.

    Matches files by glob pattern ``spike3_*.{json,csv,md}``.

    Args:
        results_dir: Local directory containing Spike 3 output files.
    """
    service = get_drive_service()
    root_id = get_or_create_folder(service, "nano-droid-spikes")
    spike3_id = get_or_create_folder(service, "spike3_hf_eval", parent_id=root_id)

    uploaded = 0
    for ext in ("json", "csv", "md"):
        for f in sorted(results_dir.glob(f"spike3_*.{ext}")):
            upload_file(service, f, spike3_id)
            uploaded += 1

    print(f"Spike 3 results uploaded to Google Drive ({uploaded} file(s)).")


def upload_smoke_test(local_path: Path) -> None:
    """Upload the Stage 1 smoke test runbook to ``nano-droid-spikes/stage1/``.

    Args:
        local_path: Path to the smoke test runbook markdown file.
    """
    service = get_drive_service()
    root_id = get_or_create_folder(service, "nano-droid-spikes")
    stage1_id = get_or_create_folder(service, "stage1", parent_id=root_id)
    upload_file(service, local_path, stage1_id)
    print("Smoke test runbook uploaded to Google Drive.")


# ── CLI ───────────────────────────────────────────────────────────


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Upload nano-droid spike results to Google Drive.")
    sub = parser.add_subparsers(dest="command")

    p_spike3 = sub.add_parser("spike3", help="Upload Spike 3 result files.")
    p_spike3.add_argument("results_dir", type=Path, help="Directory containing spike3_* files.")

    p_smoke = sub.add_parser("smoke", help="Upload Stage 1 smoke test runbook.")
    p_smoke.add_argument("runbook", type=Path, help="Path to nanobot_local_install.md.")

    args = parser.parse_args()
    if args.command == "spike3":
        upload_spike3_results(args.results_dir)
    elif args.command == "smoke":
        upload_smoke_test(args.runbook)
    else:
        parser.print_help()
        sys.exit(1)
