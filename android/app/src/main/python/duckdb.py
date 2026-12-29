"""The part of DuckDB that server.py uses, on top of SQLite. DuckDB has no Android build."""
import json
import math
import re
import sqlite3
from datetime import date, datetime

Error = sqlite3.Error


class StatementType:
    SELECT = "SELECT"
    OTHER = "OTHER"


class Statement:
    def __init__(self, kind):
        self.type = kind


def _day(raw):
    text = raw.decode()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return text


sqlite3.register_converter("date", _day)
sqlite3.register_converter("boolean", lambda raw: raw not in (b"0", b""))
sqlite3.register_adapter(date, date.isoformat)
sqlite3.register_adapter(datetime, lambda d: d.date().isoformat())


class AnyValue:
    def __init__(self):
        self.value = None

    def step(self, value):
        if self.value is None:
            self.value = value

    def finalize(self):
        return self.value


def plain(value):
    """A value from a pandas table as something SQLite can hold."""
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()[:10]
    if hasattr(value, "item"):
        value = value.item()
    return None if isinstance(value, float) and math.isnan(value) else value


class Connection:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None, detect_types=sqlite3.PARSE_DECLTYPES)
        self.db.create_aggregate("any_value", 1, AnyValue)
        self.db.create_function("greatest", -1, lambda *v: max((x for x in v if x is not None), default=None))
        self.cursor = None

    def execute(self, query, args=None):
        head = query.lstrip().lower()
        if head.startswith("create sequence"):  # numbering comes from "autoincrement" below
            query = "select 1 where 0"
        elif found := re.match(r"\s*alter table (\w+) add column if not exists (\w+) (.+)", query, re.I | re.S):
            table, column, kind = found.groups()
            have = [row[1] for row in self.db.execute(f"pragma table_info({table})")]
            query = "select 1 where 0" if column in have else f"alter table {table} add column {column} {kind}"
        elif found := re.match(r"\s*create table if not exists (\w+) as select \* from (\w+) limit 0\s*$", query, re.I):
            # Copy the definition itself: "create ... as select" would forget which columns are dates.
            copy, source = found.groups()
            made = self.db.execute("select sql from sqlite_master where name=?", [source]).fetchone()[0]
            query = re.sub(r"^CREATE TABLE \w+", f"create table if not exists {copy}", made, flags=re.I)
        query = re.sub(r"integer default nextval\('\w+'\)", "integer primary key autoincrement", query)
        self.cursor = self.db.execute(query, list(args or []))
        return self

    @property
    def description(self):
        return self.cursor.description if self.cursor else None

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()

    def fetchmany(self, size):
        return self.cursor.fetchmany(size)

    def register(self, name, frame):
        columns = ", ".join(f'"{c}"' for c in frame.columns)
        self.db.execute(f'create temp table "{name}" ({columns})')
        self.db.executemany(f'insert into "{name}" values({",".join("?" * len(frame.columns))})',
                            ([plain(v) for v in row] for row in frame.itertuples(index=False, name=None)))

    def unregister(self, name):
        self.db.execute(f'drop table temp."{name}"')

    def extract_statements(self, query):
        """Count the statements, and let only a reading one be called SELECT."""
        parts, current = [], ""
        for piece in re.split("(;)", query):
            current += piece
            if piece == ";" and sqlite3.complete_statement(current):
                parts.append(current)
                current = ""
        parts.append(current)
        parts = [p for p in parts if re.sub(r"--[^\n]*|/\*.*?\*/|;", "", p, flags=re.S).strip()]
        return [Statement(StatementType.SELECT if self._only_reads(p) else StatementType.OTHER) for p in parts]

    def _only_reads(self, query):
        reading = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, 33}  # 33: recursive query
        self.db.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in reading else sqlite3.SQLITE_DENY)
        try:
            self.db.execute("explain " + query)
            return True
        except sqlite3.DatabaseError as e:
            if "not authorized" in str(e):
                return False
            raise
        finally:
            self.db.set_authorizer(None)


def connect(path, config=None):
    return Connection(path)
