"""The program TextTest runs for each OSPOS test.

It gives the test its own database and web server, opens OSPOS in headless Edge, runs the test's
use_case.py if there is one, and saves the pages it sees as HTML for TextTest to print as text.
"""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import step_definitions

RIG_DIR = Path(__file__).resolve().parent
REPO_ROOT = RIG_DIR.parent
PHP_INI_DIR = RIG_DIR / "php"
DB_HOST = "127.0.0.1"
DB_PORT = "3306"
DB_USER = "texttest"
DEFAULT_MARIADB_CLIENT = r"C:\Program Files\MariaDB 13.1\bin\mariadb.exe"
SERVER_START_TIMEOUT_SECONDS = 60


def db_password() -> str:
    password = os.environ.get("TEXTTEST_MYSQL_PASSWORD")
    if not password:
        sys.exit("TEXTTEST_MYSQL_PASSWORD is not set")
    return password


def run_sql(sql: str, password: str) -> None:
    client = os.environ.get("MARIADB_CLIENT", DEFAULT_MARIADB_CLIENT)
    subprocess.run(
        [
            client,
            f"--host={DB_HOST}",
            f"--port={DB_PORT}",
            f"--user={DB_USER}",
            "--skip-ssl-verify-server-cert",
            f"--execute={sql}",
        ],
        env={**os.environ, "MYSQL_PWD": password},
        check=True,
        stdout=subprocess.DEVNULL,
    )


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def app_environment(db_name: str, password: str, port: int) -> dict[str, str]:
    # Not "testing": CodeIgniter's testing mode expects PHPUnit and never starts real sessions.
    settings = {
        "CI_ENVIRONMENT": "production",
        "app.allowedHostnames": f"localhost:{port}",
        "database.default.hostname": DB_HOST,
        "database.default.port": DB_PORT,
        "database.default.database": db_name,
        "database.default.username": DB_USER,
        "database.default.password": password,
    }
    return {
        **os.environ,
        # A leading path separator adds the directory to PHP's own scan directory, not replace it.
        "PHP_INI_SCAN_DIR": os.pathsep + str(PHP_INI_DIR),
        "TEXTTEST_RIG_DIR": RIG_DIR.as_posix(),
        "TEXTTEST_OSPOS_SETTINGS": json.dumps(settings),
    }


def migrate(env: dict[str, str], db_name: str, password: str) -> None:
    subprocess.run(
        ["php", "spark", "migrate", "--all"],
        cwd=REPO_ROOT,
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    # spark migrate exits with 0 even when it cannot reach the database.
    run_sql(f"SELECT 1 FROM `{db_name}`.ospos_migrations LIMIT 1", password)


def start_server(env: dict[str, str], port: int) -> subprocess.Popen:
    with Path("server.log").open("w") as log:
        return subprocess.Popen(
            ["php", "spark", "serve", "--port", str(port)],
            cwd=REPO_ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )


def wait_until_answering(url: str, server: subprocess.Popen) -> None:
    deadline = time.monotonic() + SERVER_START_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if server.poll() is not None:
            sys.exit(f"php spark serve stopped with exit code {server.returncode}; see server.log")
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except urllib.error.HTTPError:
            return
        except OSError:
            time.sleep(0.2)
    sys.exit(f"Server did not answer at {url} within {SERVER_START_TIMEOUT_SECONDS}s")


def stop_server(server: subprocess.Popen) -> None:
    # spark serve runs the PHP built-in server as a child process, so the whole tree must go.
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(server.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        server.terminate()
    server.wait()


def run_use_case(driver, use_case: Path) -> None:
    code = compile(use_case.read_text(encoding="utf-8"), str(use_case), "exec")
    exec(code, {"driver": driver, "steps": step_definitions})


def main() -> None:
    password = db_password()
    db_name = f"osposdb_{os.getpid()}"
    port = free_port()
    env = app_environment(db_name, password, port)

    run_sql(f"CREATE DATABASE `{db_name}`", password)
    server = None
    driver = None
    use_case = Path("use_case.py")
    try:
        migrate(env, db_name, password)
        server = start_server(env, port)
        base_url = f"http://localhost:{port}"
        wait_until_answering(base_url + "/login", server)
        driver = step_definitions.setup(base_url)
        step_definitions.print_html_page(driver, "start")
        if use_case.exists():
            run_use_case(driver, use_case)
    finally:
        if driver is not None:
            if use_case.exists():
                step_definitions.print_html_page(driver, "end")
            step_definitions.close(driver)
        if server is not None:
            stop_server(server)
        run_sql(f"DROP DATABASE `{db_name}`", password)


if __name__ == "__main__":
    main()
