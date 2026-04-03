# Recovery benchmark (SQLite vs Redis)

Controlled lab setup that compares **recovery time** after a simulated failure for **SQLite** (local file, WAL + `synchronous=FULL`) and **Redis** (`redis:7.2-alpine`, AOF `appendfsync everysec`). It also runs a separate **corruption** path: SQLite file tampering + `PRAGMA integrity_check` + restore from `.bak`, and Redis AOF tail garbage + restart.

Full methodology, acceptance criteria, and recorded numbers are in [LAB-RAPPORT-recovery-benchmark.md](./LAB-RAPPORT-recovery-benchmark.md).

## Prerequisites

- **Docker** and **Docker Compose** (Redis runs in a container named `recovery_redis`; the script uses `docker kill`, `docker start`, and `docker exec`).
- **Python 3.12+** on the machine where you run the benchmark script.
- Python package: `redis==5.2.1` (see [Dockerfile.benchmark](./Dockerfile.benchmark)).

The Redis recovery steps require the **Docker CLI on the same host as the script**. Running only the `benchmark` service from Compose without mounting the Docker socket will not be able to restart Redis unless you adapt the setup.

## Quick start (recommended)

1. Start Redis and the SQLite sidecar (SQLite data directory is optional for the script; the benchmark uses Python’s built-in `sqlite3` on a file path you choose):

   ```bash
   docker compose up -d --build redis sqlite
   ```

2. Install the dependency and run from this directory:

   ```bash
   pip install redis==5.2.1
   python benchmark_recovery.py
   ```

3. Large dataset (~1 GiB per store, same as the lab report):

   ```bash
   python benchmark_recovery.py --dataset-gb 1
   ```

Default `REDIS_HOST` is `localhost` and port `6379` (mapped by Compose). SQLite file defaults to `sqlite_recovery.db` in the current working directory unless overridden.

## CLI and environment

| Option | Description |
|--------|-------------|
| `--dataset-gb N` | Approximate size to seed in each datastore (default `1.0` GiB). |
| `--inside-docker` | Suppresses the “use Compose” tip; Compose sets this for the `benchmark` service. |

| Variable | Meaning |
|----------|---------|
| `REDIS_HOST` | Redis hostname (Compose `benchmark` service sets `redis`). |
| `SQLITE_PATH` | Path to the SQLite database file (Compose example: `/data/sqlite_recovery.db`). |
| `TARGET_BYTES` | Usually set internally from `--dataset-gb`; size target for seeding. |

## What the script does (short)

1. Seeds SQLite and Redis with ~`N` GiB of 2 MiB blobs (keys/rows).
2. **Failure/restart:** SQLite — subprocess crash mid-transaction; then times open + `integrity_check` + `COUNT(*)`. Redis — `docker kill recovery_redis`, `docker start`, then time until `PING` + first `GET`.
3. **Corruption:** SQLite — overwrite bytes in the DB file, detect with `integrity_check`, restore from `.bak`. Redis — append garbage to AOF tail, kill/start, validate with `GET`.

Results are printed to stdout (seconds and a simple faster/slower ratio).

## Files

| File | Role |
|------|------|
| `benchmark_recovery.py` | Benchmark entrypoint |
| `docker-compose.yml` | `redis`, `sqlite` helper container, optional `benchmark` image |
| `Dockerfile.benchmark` | Python 3.12 image with `redis` client |
| `LAB-RAPPORT-recovery-benchmark.md` | Lab report |

## Compose service `benchmark`

`docker-compose.yml` defines a `benchmark` service that runs `python benchmark_recovery.py --inside-docker` with `REDIS_HOST=redis` and SQLite on a volume. For Redis kill/start/exec to work from inside that container, the Docker socket must be available to it (not enabled in this repo by default). Prefer the **host Python + `redis` + `sqlite` services** workflow above unless you extend Compose for DinD or socket access.
