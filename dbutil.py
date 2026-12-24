"""SQLite helper: a connection that also CLOSES when its `with` block ends.

sqlite3's own context manager only commits or rolls back; it leaves the file
handle open. Opening a connection per call therefore leaked one descriptor per
request and, after a few hours of background price refreshes, crashed with
"OSError: [Errno 24] Too many open files" on macOS (default limit 256).
"""
from __future__ import annotations

import sqlite3


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


def connect(path: str, **kw) -> sqlite3.Connection:
    kw.setdefault("timeout", 10)
    return sqlite3.connect(path, factory=ClosingConnection, **kw)
