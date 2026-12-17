"""The program TextTest runs for each OSPOS test.

It gives the test its own database and web server, opens OSPOS in headless Edge, runs the test's
use_case.py, which saves each page it wants checked as HTML (print_page) for TextTest to print as
text.
At the end it writes what the use case changed in the database, for TextTest to compare too.

Running the migrations takes about 20 seconds, so the rig runs them only when they have changed
and otherwise loads the database they made from a snapshot (see db_snapshot.py). The snapshot is
ospos_schema_<fingerprint>.sql in TextTest's temporary folder (TEXTTEST_TMP, normally
~/.texttest/tmp); delete it to force a rebuild.
"""

import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

import pyodbc
from dbtext import MySQL_DBText

import db_snapshot
import step_definitions

RIG_DIR = Path(__file__).resolve().parent
REPO_ROOT = RIG_DIR.parent
PHP_INI_DIR = RIG_DIR / "php"
DB_HOST = "127.0.0.1"
DB_PORT = "3306"
DB_USER = "texttest"
SERVER_START_TIMEOUT_SECONDS = 60
# TextTest copies the test's starting data, one .table file per table, into the sandbox itself.
STARTING_DATA_DIR = "."
# The database as it is before the use case runs: migrations plus starting data.
START_STATE_DIR = "db_start"
# Rows every page view writes, which say nothing about the scenario.
TABLES_NOT_COMPARED = "ospos_sessions"
# OSPOS's own cache, in the test's sandbox.
APP_CACHE_DIR = "app_cache"
# Where schema snapshots go when the rig runs outside TextTest, with no TEXTTEST_TMP.
FALLBACK_SCHEMA_CACHE_DIR = RIG_DIR / "cache"
# Whatever decides what a schema snapshot holds: the migrations, and the code that writes the file.
# Migrations also use a few models and libraries, which rarely change what a new database gets;
# after changing those, delete the snapshot.
SCHEMA_SNAPSHOT_SOURCES = (
    REPO_ROOT / "app" / "Database" / "Migrations",
    REPO_ROOT / "app" / "Helpers" / "migration_helper.php",
    RIG_DIR / "db_snapshot.py",
)


def db_password() -> str:
    password = os.environ.get("TEXTTEST_MYSQL_PASSWORD")
    if not password:
        raise RuntimeError("TEXTTEST_MYSQL_PASSWORD is not set")
    return password


def odbc_braced(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


class OsposDBText(MySQL_DBText):
    """dbtext's MySQL support logs in as root to a 'master' database; this uses the test user."""

    @classmethod
    def make_connection_string_template(cls) -> str:
        password = odbc_braced(db_password()).replace("%", "%%")
        return (
            f"DRIVER={{{cls.get_driver()}}};SERVER={DB_HOST};PORT={DB_PORT};USER={DB_USER};"
            f"PWD={password};OPTION=3;DATABASE=%s;"
        )

    def read_tables_dir(self, ttcxn, tables_dir_name):
        # dbtext loads the files alphabetically and retries a table whose foreign keys fail, but
        # the MySQL ODBC driver reports that failure as a general error, so the retry never runs.
        ttcxn.cursor().execute("SET FOREIGN_KEY_CHECKS = 0")
        try:
            super().read_tables_dir(ttcxn, tables_dir_name)
        finally:
            ttcxn.cursor().execute("SET FOREIGN_KEY_CHECKS = 1")

    def convert_to_row_dicts(self, rows, colinfo):
        # DECIMAL columns come back as Decimal('8.00') but are read from the start state as "8.00",
        # and the two never compare equal, so every row with a price would count as updated.
        return [
            {name: str(value) if isinstance(value, Decimal) else value for name, value in row.items()}
            for row in super().convert_to_row_dicts(rows, colinfo)
        ]


def create_database(db_name: str) -> OsposDBText:
    # Connecting without a database lets the test user create one, with no 'master' needed.
    server = OsposDBText.make_connection("")
    db = OsposDBText(db_name, master_connection=server)
    db.create_empty_db()
    return db


def schema_snapshot(password: str, port: int) -> Path:
    # TextTest's own temporary folder outlives its runs, and every checkout of OSPOS shares it,
    # so a new worktree reuses the snapshot of any other with the same migrations.
    texttest_tmp = os.environ.get("TEXTTEST_TMP")
    cache = db_snapshot.SnapshotCache(
        Path(texttest_tmp) if texttest_tmp else FALLBACK_SCHEMA_CACHE_DIR, "ospos_schema_"
    )
    return cache.get(
        db_snapshot.fingerprint(SCHEMA_SNAPSHOT_SOURCES, REPO_ROOT),
        lambda path: build_schema_snapshot(password, port, path),
    )


def build_schema_snapshot(password: str, port: int, path: Path) -> None:
    db_name = f"osposdb_build_{os.getpid()}"
    db = create_database(db_name)
    try:
        migrate(app_environment(db_name, password, port), db)
        with db.make_connection(db_name) as connection:
            db_snapshot.save(
                connection,
                path,
                header="The database php spark migrate makes, saved by test_rig.py for every"
                " test to load.\nDelete this file to have the next test run the migrations again.",
            )
    finally:
        db.drop()


def load_starting_data(db: OsposDBText, snapshot: Path) -> None:
    # dbtext runs the schema snapshot, then reads the test's .table files.
    db.populate_empty_db(str(snapshot), tables_dir=STARTING_DATA_DIR, encoding="utf-8")
    Path(START_STATE_DIR).mkdir()
    with db.make_connection(db.database_name) as connection:
        db.write_all_tables(
            str(Path(START_STATE_DIR, "${table_name}.json")), [], connection, TABLES_NOT_COMPARED
        )


def item_numbers_by_name(db: OsposDBText) -> dict[str, str]:
    # Use cases name items as the scenarios do; the register needs the number a scanner would send.
    # Item kits are scanned the same way, by the number on their label, so they are in the map too.
    rows = db.query(
        f"SELECT name, item_number FROM `{db.database_name}`.ospos_items"
        " WHERE deleted = 0 AND item_number IS NOT NULL"
        f" UNION ALL SELECT name, item_kit_number FROM `{db.database_name}`.ospos_item_kits"
        " WHERE item_kit_number IS NOT NULL"
    ).fetchall()
    item_numbers = {}
    for name, item_number in rows:
        if name in item_numbers:
            raise ValueError(f"Two items are named '{name}', so a use case can't tell them apart")
        item_numbers[name] = item_number
    return item_numbers


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def app_cache_dir() -> Path:
    cache_dir = Path(APP_CACHE_DIR).resolve()
    cache_dir.mkdir(exist_ok=True)
    return cache_dir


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
        # OSPOS's file cache holds the login rate limiter's counts and the configuration settings.
        # A cache shared with other tests and the dev server would let earlier logins lock this
        # test out, and let settings leak between databases.
        "cache.file.storePath": str(app_cache_dir()),
    }
    return {
        **os.environ,
        # A leading path separator adds the directory to PHP's own scan directory, not replace it.
        "PHP_INI_SCAN_DIR": os.pathsep + str(PHP_INI_DIR),
        "TEXTTEST_RIG_DIR": RIG_DIR.as_posix(),
        "TEXTTEST_OSPOS_SETTINGS": json.dumps(settings),
    }


def migrate(env: dict[str, str], db: OsposDBText) -> None:
    subprocess.run(
        ["php", "spark", "migrate", "--all"],
        cwd=REPO_ROOT,
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    # spark migrate exits with 0 even when it cannot reach the database.
    try:
        db.query(f"SELECT 1 FROM `{db.database_name}`.ospos_migrations LIMIT 1")
    except pyodbc.Error as error:
        raise RuntimeError("php spark migrate did not create the tables") from error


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
            raise RuntimeError(
                f"php spark serve stopped with exit code {server.returncode}; see server.log"
            )
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except urllib.error.HTTPError:
            return
        except OSError:
            time.sleep(0.2)
    raise TimeoutError(f"Server did not answer at {url} within {SERVER_START_TIMEOUT_SECONDS}s")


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


def run_use_case(use_case: Path) -> None:
    code = compile(use_case.read_text(encoding="utf-8"), str(use_case), "exec")
    exec(code, {})


def main() -> None:
    password = db_password()
    db_name = f"osposdb_{os.getpid()}"
    port = free_port()
    env = app_environment(db_name, password, port)
    snapshot = schema_snapshot(password, port)

    db = create_database(db_name)
    server = None
    use_case = Path("use_case.py")
    try:
        load_starting_data(db, snapshot)
        server = start_server(env, port)
        base_url = f"http://localhost:{port}"
        wait_until_answering(base_url + "/login", server)
        step_definitions.setup(base_url, item_numbers_by_name(db))
        if use_case.exists():
            run_use_case(use_case)
    finally:
        if step_definitions.is_open():
            step_definitions.close()
        if server is not None:
            stop_server(server)
            db.dumpchanges(
                "db_{type}.ospos", tables_dir=START_STATE_DIR, exclude=TABLES_NOT_COMPARED
            )
        db.drop()


if __name__ == "__main__":
    main()
