"""
Minimal Flask integration example for DiskMemory.

Demonstrates read caching, async writes, raw SQL fallback, and invalidation.

Usage:
    python example_flask.py

Endpoints:
    GET  /api/product/<id>        — cached product lookup
    GET  /api/products            — batch fetch (cached hits + DB misses)
    GET  /api/product/<id>/update — write-through: cache + async SQLite sync
    POST /api/product/<id>/view   — direct SQL (increment) + cache invalidation
    GET  /api/categories          — fresh-from-DB, cached for subsequent lookups
    GET  /api/stats               — cache health
    GET  /api/snapshot/save       — persist cache to JSON
    GET  /api/snapshot/load       — restore cache from JSON
"""

from flask import Flask, jsonify
from diskmemory import DiskMemory

app = Flask(__name__)
cache = DiskMemory("store.db")


# -- Cached read (lazy-loaded, stays hot in RAM) ----------------------------

@app.route("/api/product/<int:pid>")
def get_product(pid: int):
    row = cache.table("products").get(pid)
    if row is None:
        return jsonify({"error": "not found"}), 404
    return jsonify(row)


# -- Batch fetch — individual rows cached after first access -----------------

@app.route("/api/products")
def list_products():
    rows = cache.table("products").get_many([1, 2, 3, 4, 5])
    return jsonify(rows)


# -- Write-through cache: RAM first + async SQLite sync -----------------------

@app.route("/api/product/<int:pid>/update")
def update_example(pid: int):
    cache.table("products").set(pid, {"id": pid, "title": "Updated title"})
    return jsonify(cache.table("products").get(pid))


# -- Direct SQL (un-cacheable operations like increment) + invalidation -------

@app.route("/api/product/<int:pid>/view", methods=["POST"])
def view_product(pid: int):
    cache.execute("UPDATE products SET views = COALESCE(views, 0) + 1 WHERE id = ?", (pid,))
    cache.table("products").invalidate(pid)
    return jsonify({"ok": True})


# -- Column query (caches returned rows) -------------------------------------

@app.route("/api/categories")
def get_categories():
    rows = cache.table("categories").all(order_by="sort, id")
    return jsonify(rows)


# -- Raw SQL for complex queries (JOINs, aggregations, etc.) -----------------

@app.route("/api/stats")
def stats():
    return jsonify({
        "hits": cache._stats_hits,
        "misses": cache._stats_misses,
        **cache.stats().__dict__,
    })


# -- Snapshot ---------------------------------------------------------------

@app.route("/api/snapshot/save")
def snapshot_save():
    cache.save_snapshot("cache_snapshot.json")
    return jsonify({"ok": True})


@app.route("/api/snapshot/load")
def snapshot_load():
    cache.load_snapshot("cache_snapshot.json")
    return jsonify({"ok": True})


# -- Entry point ------------------------------------------------------------

if __name__ == "__main__":
    app.run(port=5001, debug=True)
