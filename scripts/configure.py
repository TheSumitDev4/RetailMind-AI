"""Create local-only secrets. Existing settings are never overwritten."""

from pathlib import Path
from secrets import token_hex
from os import open as create, O_WRONLY, O_CREAT, O_EXCL, fdopen

target = Path(".env")
if target.exists():
    raise SystemExit(".env already exists, keeping current configuration.")
template = Path(".env.example").read_text()
for k in ("ADMIN_PASSWORD", "POSTGRES_PASSWORD"):
    template = template.replace(k + "=", k + "=" + token_hex(20))
with fdopen(create(target, O_WRONLY | O_CREAT | O_EXCL, 0o600), "w") as stream:
    stream.write(template)
print("Generated private .env. Sign in as admin using ADMIN_PASSWORD from this file.")
