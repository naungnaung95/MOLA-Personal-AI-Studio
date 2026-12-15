import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

url = os.environ.get("DATABASE_URL")
if url:
    from sqlalchemy import create_engine, text
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)


def uid():
    return str(uuid.uuid4())


def now():
    return int(time.time())


def schema():
    return Path(__file__).with_name("schema.sql").read_text()


class DB:
    def __init__(self, conn):
        self.conn = conn
        self.lock = " FOR UPDATE" if url else ""

    def run(self, sql, **params):
        if url:
            return self.conn.execute(text(sql), params)
        return self.conn.execute(sql, params)

    def rows(self, sql, **params):
        result = self.run(sql, **params)
        return [{k: str(v) if isinstance(v, uuid.UUID) else v for k,v in dict(row).items()}
                for row in (result.mappings() if url else result)]

    def one(self, sql, **params):
        return next(iter(self.rows(sql, **params)), None)


@contextmanager
def transaction():
    if url:
        with engine.begin() as conn:
            yield DB(conn)
    else:
        conn = sqlite3.connect(os.environ["MOLA_TEST_DB"], timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                yield DB(conn)
        finally:
            conn.close()
