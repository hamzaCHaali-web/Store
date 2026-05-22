"""
DiskMemory — intelligent in-memory acceleration layer for SQLite.

A minimal, modern cache that sits between your Python server and SQLite.
Hot rows live in RAM; cold rows auto-evict. Writes go to RAM first,
then sync to SQLite asynchronously.

Works with any Python framework — Flask, FastAPI, Django, plain servers.

Usage:
    from diskmemory import DiskMemory

    cache = DiskMemory("store.db")

    # Simple PK lookup (lazy-loaded, cached)
    row = cache.table("products").get(42)

    # Raw SQL for complex queries (not cached)
    rows = cache.query("SELECT * FROM products WHERE price > ?", (100,))

    # Write to cache + async SQLite sync
    cache.table("products").set(42, {"id": 42, "title": "New"})

    # Remove from cache (after direct DB write elsewhere)
    cache.table("products").invalidate(42)

    # Stats
    print(cache.stats())

    with cache:
        # auto-closes on exit
        pass
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import queue
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

try:
    import psutil
except ImportError:
    psutil = None


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

@dataclass
class DiskMemoryStats:
    """Snapshot of cache health at a point in time."""

    cache_size: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    hot_tables: list[str] = field(default_factory=list)
    ram_usage_mb: float = 0.0
    queued_ops: int = 0
    total_rows_cached: int = 0


# ---------------------------------------------------------------------------
# Internal item wrapper — tracks access frequency & recency
# ---------------------------------------------------------------------------

class _CacheItem:
    __slots__ = ("data", "hits", "loaded_at")

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.hits = 1
        self.loaded_at = time.monotonic()


# ---------------------------------------------------------------------------
# Per-table cache
# ---------------------------------------------------------------------------

class TableCache:
    """Lazy-loading, LRU-evicted cache for a single SQLite table.

    Thread-safe.  Writes hit RAM immediately and are queued for SQLite sync.
    """

    def __init__(
        self,
        db: "DiskMemory",
        table_name: str,
        max_size: int = 2000,
        pk: str = "id",
    ) -> None:
        self._db = db
        self._name = table_name
        self._max_size = max_size
        self._pk = pk

        self._lock = threading.Lock()
        self._items: OrderedDict[Any, _CacheItem] = OrderedDict()

    # -- public read API ---------------------------------------------------

    def get(self, key: Any) -> Optional[dict[str, Any]]:
        """Return a single row by primary-key value (lazy loaded)."""
        with self._lock:
            item = self._items.get(key)
            if item is not None:
                item.hits += 1
                self._items.move_to_end(key)
                self._db._stats_hits += 1
                return dict(item.data)

        self._db._stats_misses += 1
        row = self._db._raw_query(self._name, self._pk, key)
        if row is None:
            return None

        with self._lock:
            self._evict_if_needed()
            self._items[key] = _CacheItem(row)
        return dict(row)

    def get_many(self, keys: list[Any]) -> list[dict[str, Any]]:
        """Batch fetch — cache hits served from RAM, misses from SQLite."""
        results: list[Optional[dict[str, Any]]] = [None] * len(keys)
        missing: list[tuple[int, Any]] = []

        with self._lock:
            for i, key in enumerate(keys):
                item = self._items.get(key)
                if item is not None:
                    item.hits += 1
                    self._items.move_to_end(key)
                    results[i] = dict(item.data)
                    self._db._stats_hits += 1
                else:
                    missing.append((i, key))
                    self._db._stats_misses += 1

        if missing:
            rows = self._db._raw_query_many(self._name, self._pk,
                                            [k for _, k in missing])
            row_map = {r[self._pk]: r for r in rows}
            with self._lock:
                for idx, key in missing:
                    row = row_map.get(key)
                    if row:
                        self._evict_if_needed()
                        self._items[key] = _CacheItem(row)
                        results[idx] = dict(row)

        return [r for r in results if r is not None]

    def all(self, order_by: str = "") -> list[dict[str, Any]]:
        """Fetch every row from SQLite, replacing cache entries.

        Best for small lookup tables (categories, settings, etc.).
        Always returns fresh data from the database.
        """
        sql = f"SELECT * FROM {self._name}"
        if order_by:
            sql += f" ORDER BY {order_by}"
        rows = self._db._raw_query_sql(sql)
        with self._lock:
            fresh: OrderedDict[Any, _CacheItem] = OrderedDict()
            for row in rows:
                key = row[self._pk]
                fresh[key] = _CacheItem(dict(row))
            self._items = fresh
        return [dict(r) for r in rows]

    def where(self, column: str, value: Any) -> list[dict[str, Any]]:
        """Query by column equality.  Caches all returned rows."""
        rows = self._db._raw_query_where(self._name, column, value)
        with self._lock:
            for row in rows:
                key = row[self._pk]
                if key not in self._items:
                    self._evict_if_needed()
                    self._items[key] = _CacheItem(row)
        return [dict(r) for r in rows]

    # -- public write API --------------------------------------------------

    def set(self, key: Any, data: dict[str, Any]) -> None:
        """Upsert — writes to RAM immediately, queues async SQLite sync."""
        with self._lock:
            exists = key in self._items
            self._items[key] = _CacheItem(dict(data))
            if not exists:
                self._evict_if_needed()
        self._db._enqueue(("upsert", self._name, key, dict(data)))

    def delete(self, key: Any) -> None:
        """Remove from cache & queue SQLite deletion."""
        with self._lock:
            self._items.pop(key, None)
        self._db._enqueue(("delete", self._name, key, None))

    def invalidate(self, key: Any) -> None:
        """Remove a single entry from cache (data stays in SQLite)."""
        with self._lock:
            self._items.pop(key, None)

    # -- lifecycle ---------------------------------------------------------

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._items)

    # -- internals ---------------------------------------------------------

    def _evict_if_needed(self) -> None:
        while len(self._items) >= self._max_size:
            self._items.popitem(last=False)

    def _cold_items(self, threshold_hits: int) -> list[Any]:
        return [k for k, v in self._items.items() if v.hits < threshold_hits]

    def _snapshot_data(self) -> dict[Any, Any]:
        with self._lock:
            return {k: v.data for k, v in self._items.items()}

    def _load_snapshot(self, data: dict[Any, Any]) -> None:
        with self._lock:
            self._items.clear()
            for k, v in data.items():
                self._items[k] = _CacheItem(v)


# ---------------------------------------------------------------------------
# Background worker
# ---------------------------------------------------------------------------

class _Worker(threading.Thread):
    """Single daemon thread: syncs writes to SQLite, evicts cold data,
    monitors memory pressure."""

    def __init__(self, db: "DiskMemory", interval: float = 2.0) -> None:
        super().__init__(daemon=True)
        self._db = db
        self._interval = interval
        self._stop_event = threading.Event()

    def run(self) -> None:
        while not self._stop_event.is_set():
            self._sync_ops()
            self._cleanup_cold()
            self._monitor_memory()
            self._stop_event.wait(self._interval)

    def stop(self) -> None:
        self._stop_event.set()

    # -- internals ---------------------------------------------------------

    def _sync_ops(self) -> None:
        q = self._db._queue
        while not q.empty():
            try:
                op, table, key, data = q.get_nowait()
                self._apply(op, table, key, data)
                q.task_done()
            except queue.Empty:
                break

    def _apply(self, op: str, table: str, key: Any, data: Any) -> None:
        conn = self._db._raw_connection()
        try:
            pk = self._db._get_pk(table)
            if op == "upsert":
                columns = ", ".join(data.keys())
                placeholders = ", ".join("?" for _ in data)
                updates = ", ".join(
                    f"{c}=excluded.{c}" for c in data if c != pk
                )
                sql = (
                    f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
                    + (f" ON CONFLICT({pk}) DO UPDATE SET {updates}" if updates
                       else "")
                )
                conn.execute(sql, list(data.values()))
            elif op == "delete":
                conn.execute(f"DELETE FROM {table} WHERE {pk}=?", (key,))
            conn.commit()
        except Exception:
            conn.rollback()
        finally:
            conn.close()

    def _cleanup_cold(self) -> None:
        for t_cache in self._db._tables.values():
            cold = t_cache._cold_items(threshold_hits=2)
            with t_cache._lock:
                for k in cold:
                    t_cache._items.pop(k, None)

    def _monitor_memory(self) -> None:
        if psutil is None:
            return
        percent = psutil.virtual_memory().percent
        if percent > 85:
            for t_cache in self._db._tables.values():
                with t_cache._lock:
                    keep = max(1, len(t_cache._items) // 5)
                    while len(t_cache._items) > keep:
                        t_cache._items.popitem(last=False)


# ---------------------------------------------------------------------------
# Main DiskMemory class
# ---------------------------------------------------------------------------

class DiskMemory:
    """Intelligent in-memory acceleration layer for SQLite.

    Parameters
    ----------
    db_path : str
        Path to SQLite database file.  Created automatically if missing.
    max_table_size : int
        Max rows cached per table (default 2000).
    memory_sync_interval : float
        Seconds between background worker cycles (default 2.0).
    """

    def __init__(
        self,
        db_path: str,
        max_table_size: int = 2000,
        memory_sync_interval: float = 2.0,
    ) -> None:
        self._db_path = Path(db_path)
        self._max_table_size = max_table_size
        self._tables: dict[str, TableCache] = {}
        self._pk_cache: dict[str, str] = {}
        self._stats_hits = 0
        self._stats_misses = 0

        self._lock = threading.Lock()
        self._queue: queue.Queue = queue.Queue()

        # Ensure parent directory exists (e.g. instance/)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

        # Open and close to ensure the DB file is created
        self._raw_connection().close()

        # start background worker
        self._worker = _Worker(self, interval=memory_sync_interval)
        self._worker.start()

    # -- public API --------------------------------------------------------

    def table(self, name: str, pk: Optional[str] = None) -> TableCache:
        """Access a table cache.  `pk` is auto-detected on first call."""
        if name not in self._tables:
            actual_pk = pk or self._get_pk(name)
            self._tables[name] = TableCache(self, name, self._max_table_size,
                                            actual_pk)
        return self._tables[name]

    def query(self, sql: str, params: tuple = (), one: bool = False
              ) -> Any:
        """Run raw SQL against SQLite (not cached).  Convenience fallback
        for complex queries (JOINs, aggregations, etc.).

        Returns list of dicts, single dict (if ``one=True``), or ``None``.
        """
        conn = self._raw_connection()
        try:
            cur = conn.execute(sql, params)
            if one:
                row = cur.fetchone()
                return dict(row) if row else None
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def execute(self, sql: str, params: tuple = ()) -> None:
        """Run a write SQL statement directly (not cached).  Useful for
        ``UPDATE ... SET x = x + 1`` or other server-side expressions.
        """
        conn = self._raw_connection()
        try:
            conn.execute(sql, params)
            conn.commit()
        except Exception:
            conn.rollback()
        finally:
            conn.close()

    def stats(self) -> DiskMemoryStats:
        """Return current cache statistics."""
        total_cached = sum(t.size for t in self._tables.values())

        hot: list[tuple[str, int]] = []
        for name, tc in self._tables.items():
            with tc._lock:
                total_hits = sum(v.hits for v in tc._items.values())
                hot.append((name, total_hits))
        hot.sort(key=lambda x: x[1], reverse=True)

        ram_mb = 0.0
        if psutil is not None:
            ram_mb = psutil.Process().memory_info().rss / 1_024**2

        return DiskMemoryStats(
            cache_size=total_cached,
            cache_hits=self._stats_hits,
            cache_misses=self._stats_misses,
            hot_tables=[h[0] for h in hot[:5]],
            ram_usage_mb=round(ram_mb, 1),
            queued_ops=self._queue.qsize(),
            total_rows_cached=total_cached,
        )

    def preload(self, table: str, keys: list[Any]) -> None:
        """Pre-fetch rows into cache in the background (predictive)."""
        t = self.table(table)
        threading.Thread(target=t.get_many, args=(keys,), daemon=True).start()

    def save_snapshot(self, path: str) -> None:
        """Save cached data to JSON file."""
        snapshot: dict[str, dict] = {}
        for name, tc in self._tables.items():
            snapshot[name] = tc._snapshot_data()
        Path(path).write_text(json.dumps(snapshot, default=str, indent=2))

    def load_snapshot(self, path: str) -> None:
        """Restore cache from a JSON snapshot file."""
        raw = json.loads(Path(path).read_text())
        for name, data in raw.items():
            self.table(name)._load_snapshot(data)

    def close(self) -> None:
        """Flush pending writes & stop background worker."""
        self._queue.join()
        self._worker.stop()

    def __enter__(self) -> "DiskMemory":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    # -- internals ---------------------------------------------------------

    def _raw_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _get_pk(self, table: str) -> str:
        if table not in self._pk_cache:
            conn = self._raw_connection()
            try:
                cursor = conn.execute(f"SELECT * FROM {table} LIMIT 0")
                self._pk_cache[table] = cursor.description[0][0]
            except Exception:
                self._pk_cache[table] = "id"
            finally:
                conn.close()
        return self._pk_cache[table]

    def _raw_query(self, table: str, pk: str, key: Any
                   ) -> Optional[dict[str, Any]]:
        conn = self._raw_connection()
        try:
            row = conn.execute(
                f"SELECT * FROM {table} WHERE {pk}=?", (key,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def _raw_query_many(self, table: str, pk: str, keys: list[Any]
                        ) -> list[dict[str, Any]]:
        if not keys:
            return []
        conn = self._raw_connection()
        placeholders = ", ".join("?" for _ in keys)
        try:
            return [
                dict(r) for r in conn.execute(
                    f"SELECT * FROM {table} WHERE {pk} IN ({placeholders})",
                    keys,
                ).fetchall()
            ]
        finally:
            conn.close()

    def _raw_query_where(self, table: str, column: str, value: Any
                         ) -> list[dict[str, Any]]:
        conn = self._raw_connection()
        try:
            return [
                dict(r) for r in conn.execute(
                    f"SELECT * FROM {table} WHERE {column}=?", (value,)
                ).fetchall()
            ]
        finally:
            conn.close()

    def _raw_query_sql(self, sql: str) -> list[dict[str, Any]]:
        conn = self._raw_connection()
        try:
            return [dict(r) for r in conn.execute(sql).fetchall()]
        finally:
            conn.close()

    def _enqueue(self, op: tuple) -> None:
        self._queue.put(op)
