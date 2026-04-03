# Labrapport: SQLite vs Redis Recovery Benchmark

## Context en onderzoeksvraag

Voor de requirement **"Systeem herstelt automatisch bij storingen"** is een vergelijkend lab uitgevoerd tussen **SQLite** en **Redis**.

De hoofdvraag:

- Welke datastore herstelt sneller na een gesimuleerde storing (**failure/restart**) onder gelijke testcondities?

## Type lab research

Dit onderzoek is opgezet als een **controlled benchmark experiment** in een gecontaineriseerde testomgeving.

- **Research type**: comparative performance lab
- **Doel**: recovery behavior meten na een storing
- **Methode**: reproduceerbare test met identieke workload-grootte per datastore
- **Focus metric**: `recovery time` (tijd tot datastore weer beschikbaar en eerste succesvolle read)

## Testomgeving

De test is uitgevoerd in Docker met `docker compose`.

- **OS (host)**: Windows 10
- **Containers**:
  - `redis:7.2-alpine`
  - `keinos/sqlite3:latest`
- **Benchmark tooling**:
  - Python 3.12
  - `redis` Python client (`redis==5.2.1`)
- **Persistency configuratie Redis**:
  - `appendonly yes` (AOF enabled)
  - `appendfsync everysec`
- **Persistency configuratie SQLite**:
  - `PRAGMA journal_mode=WAL`
  - `PRAGMA synchronous=FULL`

## Testdesign

### 1) Data seeding

Voor beide datastores is eerst data geladen.

- Kleine baseline run:
  - SQLite: 40.000 rows
  - Redis: 40.000 keys
- Grote run:
  - ~1 GiB per datastore
  - Implementatie: 512 records/keys van elk 2 MiB payload

### 2) Failure simulatie

- **SQLite failure simulation**:
  - Subprocess opent transaction
  - Ongecommitte data wordt geschreven
  - Proces wordt abrupt beëindigd via `os._exit(1)` (simulated crash)
- **Redis failure simulation**:
  - Container wordt hard gestopt met `docker kill recovery_redis`
  - Daarna direct restart met `docker start recovery_redis`

### 3) Recovery meting

- **SQLite recovery measured as**:
  - Tijd vanaf `sqlite3.connect(...)` tot en met eerste `integrity_check` + `COUNT(*)`
- **Redis recovery measured as**:
  - Tijd vanaf container `start` tot succesvolle `PING` + eerste `GET` probe

Deze aanpak meet de praktische service-readiness na storing, niet alleen process start.

## Acceptatiecriteria

Voor de requirement "Systeem herstelt automatisch bij storingen" zijn de volgende criteria gehanteerd:

- **C1 - Recoverability**: datastore komt na failure automatisch terug in operationele state
- **C2 - Data availability**: bestaande data blijft leesbaar na recovery
- **C3 - Recovery speed**: gemeten `recovery time` is zo laag mogelijk
- **C4 - Reproducibility**: test is opnieuw uitvoerbaar met hetzelfde script en compose setup

## Resultaten

### Run A - Baseline dataset

- SQLite recovery time: `0.009362s` (`rows=40000`)
- Redis recovery time: `0.485115s` (`probe=100`)
- Observatie: **SQLite ~51.81x sneller** in deze baseline run

### Run B - Large dataset (~1 GiB)

- SQLite recovery time: `0.638981s` (`rows=512` met 2 MiB payload)
- Redis recovery time: `2.192655s` (`probe_size=2097152`)
- Observatie: **SQLite ~3.43x sneller** in deze 1 GiB run

### Run C - Full rerun met corruption benchmark (~1 GiB)

#### C1) Recovery benchmark (failure/restart)

- SQLite recovery time: `0.576363s` (`rows=512`)
- Redis recovery time: `2.523144s` (`probe_size=2097152`)
- Observatie: **SQLite ~4.38x sneller** in deze rerun

#### C2) Corruption recovery benchmark

- **SQLite corruption test**:
  - Corruptie-injectie: bytes overschreven in database file
  - Detectie via `PRAGMA integrity_check`
  - Recovery-strategie: restore vanaf `.bak` backup en her-validatie
  - Resultaat: `5.102273s` (`detected=True`, `integrity_after=ok`, `rows=512`)
- **Redis corruption test**:
  - Corruptie-injectie: garbage bytes toegevoegd aan AOF tail
  - Recovery-strategie: restart en AOF-load met validatie via `GET` probe
  - Resultaat: `2.414393s` (`probe_size=2097152`)
- Observatie: **Redis ~2.11x sneller** in deze corruption recovery run

## Analyse

- Beide systemen voldoen aan **C1 (Recoverability)**: na storing komen beide weer online.
- Beide systemen voldoen aan **C2 (Data availability)**: data was na recovery leesbaar.
- Op **C3 (Recovery speed)** presteerde SQLite sneller in de reguliere failure/restart runs.
- In de specifieke corruption benchmark was Redis sneller in recovery-tijd, terwijl SQLite expliciete integriteitsdetectie + restore liet zien.
- De uitkomst is dus scenario-afhankelijk: *failure/restart* en *corruption recovery* geven een ander performance-profiel.

## Voordelen per systeem (corruption context)

### SQLite voordelen

- **Integrity control**: met `PRAGMA integrity_check` is corruptie expliciet detecteerbaar in de testflow.
- **Consistentie op file-niveau**: `WAL` + `synchronous=FULL` ondersteunt een sterke durability/consistency baseline.
- **Transparante recovery workflow**: backup/restore op file-niveau is eenvoudig te automatiseren en te auditen.
- **Embedded architecture**: geen aparte database server nodig, dus minder network/service dependencies.

### Redis voordelen

- **Snellere corruption recovery in deze benchmark**: in Run C2 herstelde Redis sneller dan SQLite.
- **AOF recovery behavior**: herstel na AOF-tail issues kan snel verlopen via restart + replay.
- **Operational flexibility**: persistence tuning (`appendonly`, `appendfsync`, rewrite) maakt scenario-optimalisatie mogelijk.
- **Fast post-recovery reads**: in-memory model geeft direct lage latency zodra de service weer ready is.

## Beperkingen en validiteit

Dit lab is betrouwbaar voor een praktische vergelijking, maar er zijn beperkingen:

- Het is een **single-host Docker setup**, geen distributed production cluster.
- Redis gebruikt `AOF everysec`; andere durability settings kunnen uitkomst beïnvloeden.
- Er is nog geen multi-run statistiek (bijv. `mean`, `p95`, `stdev`) over veel iteraties.
- Het failure model verschilt functioneel:
  - SQLite: crash in client process tijdens uncommitted transaction
  - Redis: hard container kill + restart

## Conclusie

Binnen deze labcondities en bij deze recovery-definitie:

- Voor **failure/restart recovery** was **SQLite sneller** in de gemeten runs (baseline en ~1 GiB).
- Voor de uitgevoerde **corruption recovery** run was **Redis sneller** in herstel-tijd.
- Voor de requirement **"Systeem herstelt automatisch bij storingen"** tonen beide oplossingen recovery capability; de beste keuze hangt af van welk storingsscenario het zwaarst weegt in de use case.

## Reproduceerbaarheid

Gebruik onderstaande stappen om de test opnieuw uit te voeren:

1. Start services:
   - `docker compose up -d --build redis sqlite`
2. Run benchmark:
   - baseline: `python benchmark_recovery.py`
   - large dataset: `python benchmark_recovery.py --dataset-gb 1`
   - full rerun incl. corruption test: `python benchmark_recovery.py --dataset-gb 1`

Bestanden:

- `docker-compose.yml`
- `benchmark_recovery.py`
- `Dockerfile.benchmark`
