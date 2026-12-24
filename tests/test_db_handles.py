"""Connections must close after each `with` block (regression: Errno 24 too many open files)."""
import os

import cache
import market_data as md


def _fds():
    return len(os.listdir("/dev/fd"))


def test_no_file_handle_leak():
    cache.init_cache_db()
    before = _fds()
    for i in range(300):
        cache.get_watchlist()
        cache.get_portfolio()
        md._disk_put(f"leak{i % 3}", {"i": i})
        md._disk_get("leak1", 100)
    assert _fds() - before < 5
