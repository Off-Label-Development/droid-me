# twin/agent/utils.py
from datetime import datetime, timezone

_DEFAULT_DATETIME_FORMAT = "%Y:%m:%d:%H:%M:%S.%f UTC"

def format_user_message(text: str, format_str: str = _DEFAULT_DATETIME_FORMAT) -> str:
    now = datetime.now(timezone.utc).strftime(format_str)
    return f"[{now}] {text}"