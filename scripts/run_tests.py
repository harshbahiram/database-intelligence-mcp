"""Run pytest against a fresh loopback-only PostgreSQL Compose project."""

import os
import secrets
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def run_smoke(temp, env, port, docker):
    """Exercise the installed wheel and image on the same isolated database."""
    env = {
        **env,
        "APP_ENV": "testing",
        "DB_HOST": "127.0.0.1",
        "DB_PORT": port,
        "DB_NAME": "mcp_test_" + env["MCP_TEST_RUN"],
        "DB_USER": "mcp_reader",
        "DB_PASSWORD": env["MCP_TEST_PASSWORD"],
        "DB_SSLMODE": "disable",
        "MCP_DB_HOST": "postgres",
        "MCP_IMAGE": "database-intelligence-mcp:smoke",
        "COMPOSE_PROJECT_NAME": "mcptest-" + env["MCP_TEST_RUN"],
    }

    def run(*args, overrides=None):
        subprocess.run(args, cwd=ROOT, env={**env, **(overrides or {})}, check=True)

    temp = Path(temp)
    run("uv", "build", "--out-dir", temp)
    install = temp / "install"
    run("uv", "venv", "--python", sys.executable, install)
    bin_dir = install / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    requirements = temp / "requirements.txt"
    run("uv", "export", "--locked", "--no-dev", "--no-emit-project", "-o", requirements, "--quiet")
    run("uv", "pip", "install", "--python", python, "--require-hashes", "-r", requirements)
    run("uv", "pip", "install", "--python", python, "--no-deps", next(temp.glob("*.whl")))
    # Test production TLS and role verification against the isolated fixture.
    pgdata = "/var/lib/postgresql/data/"
    docker(
        "exec",
        "-T",
        "-u",
        "postgres",
        "postgres",
        "openssl",
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-days",
        "1",
        "-subj",
        "/CN=localhost",
        "-addext",
        "subjectAltName=IP:127.0.0.1",
        "-keyout",
        pgdata + "server.key",
        "-out",
        pgdata + "server.crt",
        capture_output=True,
    )
    docker(
        "exec",
        "-T",
        "-u",
        "postgres",
        "postgres",
        "psql",
        "-Xq",
        "-v",
        "ON_ERROR_STOP=1",
        "-d",
        env["DB_NAME"],
        input="ALTER SYSTEM SET ssl = on;\nSELECT pg_reload_conf();",
    )
    ca = temp / "fixture.crt"
    docker("cp", "postgres:" + pgdata + "server.crt", str(ca))
    run(
        sys.executable,
        "scripts/package_smoke_test.py",
        "--executable",
        bin_dir / ("database-mcp.exe" if os.name == "nt" else "database-mcp"),
        overrides={"APP_ENV": "production", "DB_SSLMODE": "verify-full", "DB_SSLROOTCERT": str(ca)},
    )
    run("docker", "build", "-t", env["MCP_IMAGE"], ".")
    run(sys.executable, "scripts/docker_smoke_test.py", "--compose-file", "compose.test.yml")
    return 0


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
                input=(ROOT / "tests/disposable.sql").read_text(encoding="utf-8"),
            )
            if sys.argv[1:] == ["--smoke"]:
                return run_smoke(temp, env, port, docker)
            test_env = {**env, "MCP_TEST_PORT": port}
            del test_env["MCP_TEST_ADMIN_PASSWORD"]
            return subprocess.run(
                [sys.executable, "-m", "pytest", *sys.argv[1:]], env=test_env, cwd=ROOT
            ).returncode
        finally:
            docker("down", "--volumes")


if __name__ == "__main__":
    sys.exit(main())
