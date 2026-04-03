import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import redis

DB_PATH = Path(os.getenv("SQLITE_PATH", "sqlite_recovery.db"))
SQLITE_BACKUP_PATH = DB_PATH.with_suffix(".bak")
REDIS_CONTAINER = "recovery_redis"
REDIS_HOST = "localhost"
REDIS_PORT = 6379
CHUNK_BYTES = 2 * 1024 * 1024


def run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(cmd)}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    return result


def wait_for_redis(host, timeout=30):
    client = redis.Redis(host=host, port=REDIS_PORT, decode_responses=False)
    start = time.perf_counter()
    while time.perf_counter() - start < timeout:
        try:
            if client.ping():
                return client
        except Exception:
            pass
        time.sleep(0.1)
    raise TimeoutError("Redis did not become ready in time.")


def prepare_sqlite(target_bytes):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=FULL;")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS sensor_data (id INTEGER PRIMARY KEY, payload BLOB);"
    )
    conn.commit()

    rows_needed = max(1, target_bytes // CHUNK_BYTES)
    payload = b"x" * CHUNK_BYTES
    with conn:
        conn.executemany(
            "INSERT INTO sensor_data(payload) VALUES (?);",
            ((payload,) for _ in range(rows_needed)),
        )
    conn.close()
    shutil.copyfile(DB_PATH, SQLITE_BACKUP_PATH)


def sqlite_recovery_benchmark():
    # Simulate abrupt process stop while an uncommitted transaction is open.
    crash_script = (
        "import sqlite3; "
        f"conn=sqlite3.connect('{DB_PATH.as_posix()}'); "
        "c=conn.cursor(); "
        "c.execute('BEGIN;'); "
        "c.execute('INSERT INTO sensor_data(payload) VALUES (?);', (b'crash',)); "
        "c.execute('INSERT INTO sensor_data(payload) VALUES (?);', (b'crash2',)); "
        "import os; os._exit(1)"
    )
    subprocess.run([sys.executable, "-c", crash_script], check=False)

    # Recovery measurement: open + first consistency operation.
    t0 = time.perf_counter()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA integrity_check;").fetchone()
    row_count = conn.execute("SELECT COUNT(*) FROM sensor_data;").fetchone()[0]
    conn.close()
    t1 = time.perf_counter()

    return {
        "recover_seconds": t1 - t0,
        "row_count_after_recovery": row_count,
    }


def redis_prepare_and_seed():
    target_bytes = int(os.getenv("TARGET_BYTES", str(1024**3)))
    host = os.getenv("REDIS_HOST", REDIS_HOST)
    client = wait_for_redis(host=host)
    client.flushall()

    keys_needed = max(1, target_bytes // CHUNK_BYTES)
    payload = b"x" * CHUNK_BYTES
    with client.pipeline(transaction=False) as pipe:
        for i in range(keys_needed):
            pipe.set(f"sensor:{i}", payload)
            if i % 25 == 0 and i != 0:
                pipe.execute()
        pipe.execute()

    # Wait for AOF fsync window for better durability consistency.
    time.sleep(1.5)


def redis_recovery_benchmark():
    host = os.getenv("REDIS_HOST", REDIS_HOST)
    run(["docker", "kill", REDIS_CONTAINER])

    t0 = time.perf_counter()
    run(["docker", "start", REDIS_CONTAINER])
    client = wait_for_redis(host=host, timeout=60)
    # First successful data read is part of recovery readiness.
    probe = client.get("sensor:100")
    t1 = time.perf_counter()

    return {
        "recover_seconds": t1 - t0,
        "probe_size_bytes": len(probe) if probe is not None else None,
    }


def sqlite_corruption_recovery_benchmark():
    # Corrupt bytes in the middle of the DB file.
    with open(DB_PATH, "r+b") as f:
        f.seek(4096)
        f.write(b"\x00" * 1024)
        f.flush()
        os.fsync(f.fileno())

    t0 = time.perf_counter()
    conn = sqlite3.connect(DB_PATH)
    integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    conn.close()
    detected = integrity != "ok"

    if detected:
        shutil.copyfile(SQLITE_BACKUP_PATH, DB_PATH)
        conn = sqlite3.connect(DB_PATH)
        integrity_after = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        rows_after = conn.execute("SELECT COUNT(*) FROM sensor_data;").fetchone()[0]
        conn.close()
    else:
        integrity_after = integrity
        conn = sqlite3.connect(DB_PATH)
        rows_after = conn.execute("SELECT COUNT(*) FROM sensor_data;").fetchone()[0]
        conn.close()

    t1 = time.perf_counter()
    return {
        "recover_seconds": t1 - t0,
        "corruption_detected": detected,
        "integrity_after_recovery": integrity_after,
        "row_count_after_recovery": rows_after,
    }


def redis_corruption_recovery_benchmark():
    host = os.getenv("REDIS_HOST", REDIS_HOST)
    client = wait_for_redis(host=host)

    # Force AOF rewrite to create compact file to corrupt.
    client.bgrewriteaof()
    time.sleep(1.5)

    # Append garbage to AOF tail. Redis typically truncates bad tail on load.
    run(
        [
            "docker",
            "exec",
            REDIS_CONTAINER,
            "sh",
            "-lc",
            "cat /dev/urandom | tr -dc 'A-Z0-9' | head -c 2048 >> /data/appendonlydir/appendonly.aof.1.incr.aof",
        ]
    )

    run(["docker", "kill", REDIS_CONTAINER])
    t0 = time.perf_counter()
    run(["docker", "start", REDIS_CONTAINER])
    client = wait_for_redis(host=host, timeout=90)
    probe = client.get("sensor:100")
    t1 = time.perf_counter()

    return {
        "recover_seconds": t1 - t0,
        "probe_size_bytes": len(probe) if probe is not None else None,
    }


def print_result(sqlite_result, redis_result, sqlite_corrupt_result, redis_corrupt_result):
    sqlite_s = sqlite_result["recover_seconds"]
    redis_s = redis_result["recover_seconds"]

    print("\n=== Recovery Benchmark Results ===")
    print(
        f"SQLite recovery time: {sqlite_s:.6f}s | rows={sqlite_result['row_count_after_recovery']}"
    )
    print(
        f"Redis recovery time : {redis_s:.6f}s | probe_size={redis_result['probe_size_bytes']}"
    )

    if sqlite_s < redis_s:
        faster = "SQLite"
        ratio = redis_s / max(sqlite_s, 1e-9)
    else:
        faster = "Redis"
        ratio = sqlite_s / max(redis_s, 1e-9)

    print(f"Faster recovery in this test: {faster} ({ratio:.2f}x)")

    print("\n=== Corruption Recovery Benchmark Results ===")
    print(
        "SQLite corruption recovery: "
        f"{sqlite_corrupt_result['recover_seconds']:.6f}s | "
        f"detected={sqlite_corrupt_result['corruption_detected']} | "
        f"integrity_after={sqlite_corrupt_result['integrity_after_recovery']} | "
        f"rows={sqlite_corrupt_result['row_count_after_recovery']}"
    )
    print(
        "Redis corruption recovery : "
        f"{redis_corrupt_result['recover_seconds']:.6f}s | "
        f"probe_size={redis_corrupt_result['probe_size_bytes']}"
    )

    if sqlite_corrupt_result["recover_seconds"] < redis_corrupt_result["recover_seconds"]:
        c_faster = "SQLite"
        c_ratio = redis_corrupt_result["recover_seconds"] / max(
            sqlite_corrupt_result["recover_seconds"], 1e-9
        )
    else:
        c_faster = "Redis"
        c_ratio = sqlite_corrupt_result["recover_seconds"] / max(
            redis_corrupt_result["recover_seconds"], 1e-9
        )
    print(f"Faster corruption recovery in this test: {c_faster} ({c_ratio:.2f}x)")


def main():
    parser = argparse.ArgumentParser(description="Benchmark SQLite vs Redis recovery speed.")
    parser.add_argument(
        "--inside-docker",
        action="store_true",
        help="Run benchmark logic inside benchmark container.",
    )
    parser.add_argument(
        "--dataset-gb",
        type=float,
        default=1.0,
        help="Approximate dataset size to seed in each datastore (GiB).",
    )
    args = parser.parse_args()
    target_bytes = int(args.dataset_gb * (1024**3))
    os.environ["TARGET_BYTES"] = str(target_bytes)

    if not args.inside_docker:
        print(
            "Tip: run this with Docker Compose so Redis is managed automatically:\n"
            "  docker compose up --build benchmark"
        )

    print("Preparing SQLite dataset...")
    print(f"Target dataset per datastore: {args.dataset_gb:.2f} GiB")
    prepare_sqlite(target_bytes=target_bytes)

    print("Preparing Redis dataset...")
    redis_prepare_and_seed()

    print("Running SQLite recovery test...")
    sqlite_result = sqlite_recovery_benchmark()

    print("Running Redis recovery test...")
    redis_result = redis_recovery_benchmark()

    print("Running SQLite corruption recovery test...")
    sqlite_corrupt_result = sqlite_corruption_recovery_benchmark()

    print("Running Redis corruption recovery test...")
    redis_corrupt_result = redis_corruption_recovery_benchmark()

    print_result(sqlite_result, redis_result, sqlite_corrupt_result, redis_corrupt_result)


if __name__ == "__main__":
    main()
