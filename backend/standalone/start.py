"""First launch for a local installation with Docker Compose."""

import os
import secrets
import subprocess
from pathlib import Path

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    path = Path(".env")
    if not path.exists():
        with os.fdopen(
            os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as f:
            f.write("COMPOSE_PROJECT_NAME=local-" + secrets.token_hex(6) + "\n")
            f.write("DB_PASSWORD=" + secrets.token_hex(24) + "\n")
            f.write("APP_PASSWORD=" + secrets.token_hex(16) + "\nAPP_PORT=8020\n")
    subprocess.run(["docker", "compose", "up", "-d", "--build", "--wait"], check=True)
    port = next(
        s.split("=", 1)[1]
        for s in path.read_text().splitlines()
        if s.startswith("APP_PORT=")
    )
    print(
        "Abra http://127.0.0.1:"
        + port
        + " com o usuário admin e a senha APP_PASSWORD do arquivo .env."
    )
