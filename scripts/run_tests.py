"""Run pytest against a fresh loopback-only PostgreSQL Compose project."""

import os
import secrets
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main():
    if os.environ.get("APP_ENV", "").strip().lower() == "production":
        raise SystemExit("Refusing production configuration.")
    run = secrets.token_hex(16)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith(("COMPOSE_", "MCP_TEST_", "DB_", "POSTGRES_", "PG"))
    }
    env.update(
        MCP_TEST_RUN=run,
        MCP_TEST_MARKER=secrets.token_hex(16),
        MCP_TEST_PASSWORD=secrets.token_urlsafe(32),
        MCP_TEST_ADMIN_PASSWORD=secrets.token_urlsafe(32),
    )
    with TemporaryDirectory() as temp:
        empty = Path(temp) / "empty.env"
        empty.touch()
        compose = [
            "docker",
            "compose",
            "--env-file",
            str(empty),
            "-p",
            f"mcptest-{run}",
            "-f",
            str(ROOT / "compose.test.yml"),
        ]

        def docker(*args, **kwargs):
            return subprocess.run(
                [*compose, *args], env=env, cwd=ROOT, text=True, check=True, **kwargs
            )

        try:
            docker("up", "-d", "--wait", "--wait-timeout", "90")
            address = docker("port", "postgres", "5432", capture_output=True).stdout.strip()
            host, port = address.rsplit(":", 1)
            if host != "127.0.0.1" or port in ("5432", "5433"):
                raise SystemExit("Unexpected disposable port mapping.")
            docker(
                "exec",
                "-T",
                "postgres",
                "psql",
                "-Xq",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "postgres",
                "-d",
                f"mcp_test_{run}",
                input=(
                    "\\getenv marker MCP_TEST_MARKER\n"
                    "COMMENT ON DATABASE :\"DBNAME\" IS :'marker';\n"
                ),
            )
            test_env = {**env, "MCP_TEST_PORT": port}
            del test_env["MCP_TEST_ADMIN_PASSWORD"]
            return subprocess.run(
                [sys.executable, "-m", "pytest", *sys.argv[1:]], env=test_env, cwd=ROOT
            ).returncode
        finally:
            docker("down", "--volumes")


if __name__ == "__main__":
    sys.exit(main())
