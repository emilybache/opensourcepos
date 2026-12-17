"""Snapshots of a MySQL or MariaDB database, cached so a slow build of it runs only when needed.

save() writes a database's tables, with their rows, as a SQL file that dbtext can load into another,
empty database: DBText.create(sqlfile=...) or populate_empty_db(sqlfile, ...). A file stands in for
the work that made the database, such as running migrations.

SnapshotCache keeps one snapshot per fingerprint of whatever the build depends on, and builds a
missing one. fingerprint() makes such a fingerprint from source files.

Nothing here knows about any particular application: callers pass ODBC connections, folders and
the function that builds the database.
"""

import datetime
import hashlib
import os
import time
from collections.abc import Callable, Iterable
from decimal import Decimal
from pathlib import Path

# dbtext's SQL file reader, written for SQL Server scripts, runs the lines between "GO" lines as
# one statement. It strips each line and skips lines starting with "--" or "/*" and any containing
# "USE [", so save() refuses a statement with such a line rather than write a file that loads
# wrongly. Row values never span lines: sql_literal escapes newlines.
STATEMENT_END = "\nGO\n"
_SKIPPED_LINE_STARTS = ("--", "/*")

_SQL_STRING_ESCAPES = str.maketrans(
    {"\\": "\\\\", "'": "\\'", "\0": "\\0", "\n": "\\n", "\r": "\\r", "\x1a": "\\Z"}
)


def sql_literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        return "X'" + value.hex() + "'"
    if isinstance(value, (datetime.date, datetime.time)):
        return f"'{value}'"
    if isinstance(value, str):
        return "'" + value.translate(_SQL_STRING_ESCAPES) + "'"
    raise TypeError(f"No SQL literal for {type(value).__name__} value {value!r}")


def statements(connection) -> list[str]:
    """The statements that make the connection's current database again, in an empty one."""
    cursor = connection.cursor()
    # The database's own default collation can differ from the server's, not only its tables'.
    charset, collation = cursor.execute(
        "SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME"
        " FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = DATABASE()"
    ).fetchone()
    result = [
        # sql_literal escapes with backslashes, which this mode would turn off.
        "SET SESSION sql_mode = REPLACE(@@sql_mode, 'NO_BACKSLASH_ESCAPES', '')",
        "SET FOREIGN_KEY_CHECKS = 0",
        f"ALTER DATABASE CHARACTER SET {charset} COLLATE {collation}",
    ]
    tables = sorted(tuple(row) for row in cursor.execute("SHOW FULL TABLES").fetchall())
    others = [name for name, kind in tables if kind != "BASE TABLE"]
    if others:
        raise RuntimeError(f"Snapshots hold only tables, but the database also has {others}")
    for table, _ in tables:
        result.append(cursor.execute(f"SHOW CREATE TABLE `{table}`").fetchone()[1])
        rows = cursor.execute(f"SELECT * FROM `{table}`").fetchall()
        if rows:
            columns = ", ".join(f"`{column[0]}`" for column in cursor.description)
            values = ",\n".join(
                "(" + ", ".join(sql_literal(value) for value in row) + ")" for row in rows
            )
            result.append(f"INSERT INTO `{table}` ({columns}) VALUES\n{values}")
    result.append("SET FOREIGN_KEY_CHECKS = 1")
    return result


def _check_dbtext_reads_whole(statement: str) -> None:
    for line in statement.splitlines():
        stripped = line.strip()
        if stripped.upper() == "GO" or stripped.startswith(_SKIPPED_LINE_STARTS) or "USE [" in line:
            raise RuntimeError(f"dbtext would not read this line of a statement as SQL: {line!r}")


def save(connection, path: Path, header: str = "") -> None:
    """Writes the file UTF-8 encoded: load it with encoding="utf-8"."""
    all_statements = statements(connection)
    for statement in all_statements:
        _check_dbtext_reads_whole(statement)
    comment = "".join(f"-- {line}\n" for line in header.splitlines())
    text = comment + "".join(statement + STATEMENT_END for statement in all_statements)
    path.write_text(text, encoding="utf-8", newline="\n")


def fingerprint(sources: Iterable[Path], root: Path) -> str:
    """Changes whenever a file in sources, or under a folder in sources, changes or is renamed."""
    digest = hashlib.sha256()
    for source in sources:
        for path in sorted(source.rglob("*")) if source.is_dir() else [source]:
            if path.is_file():
                digest.update(path.relative_to(root).as_posix().encode() + b"\0")
                digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()[:16]


class SnapshotCache:
    """Snapshot files named <prefix><fingerprint>.sql in one folder, which several users may share.

    Processes running at the same time may each build a missing snapshot; each writes the same
    file. A snapshot no one has used for unused_days is deleted the next time one is built.
    """

    def __init__(self, folder: Path, prefix: str, unused_days: int = 14):
        self.folder = folder
        self.prefix = prefix
        self.unused_days = unused_days

    def get(self, fingerprint: str, build: Callable[[Path], None]) -> Path:
        """The snapshot for fingerprint, made first by build(path) if there is none."""
        snapshot = self.folder / f"{self.prefix}{fingerprint}.sql"
        if snapshot.exists():
            # Marks it as in use, so remove_unused keeps it.
            os.utime(snapshot)
            return snapshot
        self.folder.mkdir(parents=True, exist_ok=True)
        self.remove_unused()
        # Built under another name first, so no one reads half a file.
        partial = snapshot.with_name(f"{snapshot.name}.{os.getpid()}.partial")
        try:
            build(partial)
            try:
                os.replace(partial, snapshot)
            except PermissionError:
                # Windows refuses to replace a file someone has open. They built the same file.
                if not snapshot.exists():
                    raise
        finally:
            partial.unlink(missing_ok=True)
        return snapshot

    def remove_unused(self) -> None:
        cutoff = time.time() - self.unused_days * 24 * 60 * 60
        for old in self.folder.glob(self.prefix + "*"):
            try:
                if old.stat().st_mtime < cutoff:
                    old.unlink()
            except OSError:
                pass  # Someone else removed it first, or has it open.
