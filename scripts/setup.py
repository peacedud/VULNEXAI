"""Generate private installation keys exactly once, using Python's standard library."""

from base64 import urlsafe_b64encode
import os
from pathlib import Path
from secrets import token_bytes, token_urlsafe

ROOT = Path(__file__).resolve().parents[1]


def initialize(root=ROOT):
    path = root / ".env"
    if path.exists():
        return False
    db_password = token_urlsafe(30)
    content = (root / ".env.example").read_text()
    content = (
        content.replace("POSTGRES_PASSWORD=", f"POSTGRES_PASSWORD={token_urlsafe(30)}")
        .replace("APP_DB_PASSWORD=", f"APP_DB_PASSWORD={db_password}")
        .replace("CHANGE_ME", db_password)
        .replace(
            "ENCRYPTION_KEY=",
            "ENCRYPTION_KEY=" + urlsafe_b64encode(token_bytes(32)).decode(),
        )
    )
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as output:
        output.write(content)
    return True


if __name__ == "__main__":
    print("Created private .env" if initialize() else "Preserved existing .env")
