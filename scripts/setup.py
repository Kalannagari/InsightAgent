"""Generate local credentials once, without overwriting existing settings."""

from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
content = (root / ".env.example").read_text()
for key in ("API_KEY", "POSTGRES_PASSWORD", "APP_PASSWORD", "READER_PASSWORD"):
    content = content.replace(f"{key}=\n", f"{key}={secrets.token_hex(24)}\n")
try:
    with (root / ".env").open("x") as stream:
        stream.write(content)
except FileExistsError:
    print("Keeping existing .env")
