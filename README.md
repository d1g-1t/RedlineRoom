# RedlineRoom

> Real-time collaborative contract redlining: CRDT (pycrdt/Yjs) over WebSocket with server-side authorization of suggestions, versions bound to content hashes, DOCX export — FastAPI, PostgreSQL LISTEN/NOTIFY.

---

## What this is

Contract negotiation by emailing `v7_final_final_redline.docx` loses edits, hides which version was “agreed”, and leaks internal comments to the counterparty. **RedlineRoom** is a negotiation room where parties edit one contract text together in track-changes mode, discuss clauses in comments, see who changed what, freeze a version with a content hash, and export DOCX with revisions Word understands.

Browser demo (best-effort): [`static/demo/index.html`](static/demo/index.html) — see [`docs/demo.md`](docs/demo.md).

---

## Tech stack

| Layer | Technology |
|---|---|
| API | FastAPI 0.151.x, Granian |
| CRDT / sync | pycrdt 0.14.10 (Yjs-compatible), WebSocket y-sync |
| DB | PostgreSQL 18.6 (asyncpg), SQLAlchemy 2.1 async, Alembic |
| Fan-out | Postgres `LISTEN/NOTIFY` (no Redis) |
| Auth | PASETO v4.public Ed25519 (pyseto) |
| Export | python-docx + lxml OOXML (`w:ins` / `w:del`) |
| Observability | structlog, OpenTelemetry |
| Config | pydantic-settings, `.env` |

---

## Ports (non-standard to avoid conflicts)

| Service | Host port | Container |
|---|---|---|
| Caddy proxy | **8188** | 8080 |
| App instance 1 | **8181** | 8080 |
| App instance 2 | **8182** | 8080 |
| PostgreSQL | **55488** | 5432 |

---

## Quick start

### Prerequisites

- Docker with Compose v2
- GNU Make
- `uv` ≥ 0.13 (optional — only for host-side `make test` / `make lint`)

### One-command bootstrap

```bash
make setup
```

This will: check Docker → copy `.env.example` → `.env` if missing → build images → generate PASETO keys into `.env` (via the app image, no host `uv`) → `docker compose up` → wait healthy → migrate → seed-demo → print URLs.

Postgres credentials use the `RR_POSTGRES_*` prefix so a shell polluted by another project’s `POSTGRES_USER` / `POSTGRES_PASSWORD` cannot override them.

### Check readiness

```bash
curl -s http://127.0.0.1:8188/readyz
# {"db":"ok","listen":"ok","migrations":"head"}
```

Interactive OpenAPI: http://127.0.0.1:8188/docs  
Demo page: http://127.0.0.1:8188/demo/

---

## Make targets

| Target | Purpose |
|---|---|
| `make setup` | Full bootstrap after clone |
| `make up` / `down` | Start / stop stack |
| `make logs` | Tail logs (`s=app1`) |
| `make ps` | Container status |
| `make migrate` | Alembic upgrade head |
| `make seed` | Seed synthetic demo room |
| `make urls` | Print service URLs |
| `make restart` | Restart apps + proxy |
| `make check-ports` | Ensure host ports free |
| `make env` / `keys` | Create `.env`; fill PASETO placeholders after build |
| `make test` | `uv run pytest` |
| `make lint` / `fmt` / `typecheck` | Ruff / mypy |
| `make clean` | Remove containers, volumes, images |

---

## Architecture

```mermaid
flowchart LR
  C1[Client A<br/>pycrdt / Yjs] -- y-sync WS --> I1
  C2[Client B] -- y-sync WS --> I2
  C1 -- events WS / REST --> I1
  subgraph I1[Instance 1: FastAPI + Granian]
    WS1[SyncEndpoint] --> G1[UpdateGuard]
    G1 --> R1[RoomHub / Room]
    R1 --> P1[UpdateLog repo]
  end
  subgraph I2[Instance 2]
    WS2[SyncEndpoint] --> G2[UpdateGuard] --> R2[Room] --> P2[UpdateLog repo]
  end
  P1 --> PG[(PostgreSQL 18<br/>room_updates, snapshots,<br/>versions, comments)]
  P2 --> PG
  PG -- LISTEN/NOTIFY --> R1
  PG -- LISTEN/NOTIFY --> R2
  BG[Lifespan jobs<br/>compaction, cleanup] --> PG
```

```mermaid
sequenceDiagram
  participant S as Suggester client
  participant E as SyncEndpoint
  participant G as UpdateGuard
  participant R as Room (Y.Doc)
  participant DB as Postgres
  participant O as Other clients
  S->>E: SYNC_UPDATE(update)
  E->>G: check(room.doc, update, member)
  G->>G: apply to copy, schema check, accepted_view before == after
  alt allowed
    G-->>E: ok
    E->>DB: INSERT room_updates + NOTIFY
    E->>R: apply_update
    R->>O: SYNC_UPDATE(update)
  else rejected
    G-->>E: reason
    E-->>S: events: update_rejected + resync
  end
```

```mermaid
erDiagram
  users ||--o{ memberships : has
  rooms ||--o{ parties : has
  rooms ||--o{ memberships : has
  rooms ||--o{ room_updates : logs
  rooms ||--o{ versions : freezes
  versions ||--o{ approvals : collects
  rooms ||--o{ comments : discusses
  rooms ||--o{ room_events : audits
```

More: [`docs/architecture.md`](docs/architecture.md).

---

## Key decisions

| Decision | ADR |
|---|---|
| CRDT (Yjs/pycrdt) vs OT | [0001](docs/adr/0001-crdt-vs-ot.md) |
| Own RoomHub with server-side update authorization | [0002](docs/adr/0002-own-room-hub.md) |
| Postgres LISTEN/NOTIFY instead of Redis | [0003](docs/adr/0003-no-broker.md) |

Comments live **outside** the CRDT (Postgres only) so `internal` visibility can be enforced on every path. Approvals bind to `sha256(accepted_canonical)` — not a signature.

---

## Track-changes model

- Suggestions are Y.Text formatting attrs `ins` / `del` with `{id,author,party,at}` (strings; ISO-8601 `Z`).
- **Accepted view**: drop `ins` ranges, keep `del` text; exclude structural `suggested.op=ins` clauses.
- **Proposed view**: opposite.
- **UpdateGuard**: every WS update is applied to a **copy**; suggester updates must leave `accepted_view` unchanged (FR-17).

---

## API overview

- REST under `/api/v1` (OpenAPI `/docs`)
- Sync WS: `/ws/rooms/{id}?ticket=`
- Events WS: `/ws/rooms/{id}/events?ticket=`
- Dev token (only `ENV=dev`): `POST /api/v1/dev/token`

### WebSocket close codes

| Code | Meaning |
|---|---|
| 4401 | Unauthorized ticket |
| 4403 | Forbidden / too many rejected updates |
| 4408 | Slow consumer |
| 4409 | Role changed |
| 4413 | Message too large |
| 4429 | Rate limited |
| 1001 | Shutdown |

---

## Testing

```bash
uv sync --all-extras
uv run pytest
uv run pytest -m "not containers and not multiinstance"
uv run ruff check . && uv run ruff format --check .
uv run mypy
```

Property tests (hypothesis profile `ci`): convergence ≥ 500 examples; guard ≥ 1000.

### Benchmark (FR-47, informational)

Target (TZ § 5.T): 20 clients × 5 edits/s → p95 delivery ≤ 100 ms, p95 guard ≤ 5 ms.

| Metric | Result (executor) |
|---|---|
| delivery p95 | run `make setup` then `uv run redline-room bench` |
| guard p95 | see bench output |
| Hardware | `x86_64` — AMD Ryzen 5 4600H with Radeon Graphics |

```bash
uv run redline-room bench --url ws://localhost:8188 --clients 20 --rate 5 --duration 30
```

---

## Limitations

- Content hash and approvals record agreement on text **inside RedlineRoom**. They are **not** an electronic signature and do **not** by themselves conclude the contract. (G1–G2)
- No end-to-end encryption by design (server must authorize CRDT updates).
- Plain-text clauses only (no tables/styles/images in the CRDT).
- DOCX Word compatibility is **not** guaranteed; OOXML details marked `[не проверено]` in [`docs/docx_export.md`](docs/docx_export.md).
- No offline client; no production SPA (CDN demo only).
- StickyIndex + emoji/surrogate behaviour follows pycrdt 0.14.10 as tested (D11).
- This software is **not legal advice**.

### FR-36 notice (API / DOCX / README)

> Content hash and approvals record agreement on this text inside RedlineRoom. They are not an electronic signature and do not by themselves conclude the contract.

---

## Legal basis (TZ § 5 only)

Quotes are for **warnings only**; the project does not make legal determinations.

**G1 — Civil Code RF Art. 160 p.1 ¶2–3** (ред. 10.06.2026, verified 20.10.2026)  
https://www.consultant.ru/document/cons_doc_LAW_5142/95f9ba225766dcfec8461f257ed0b179d032c5b7/

> «Письменная форма сделки считается соблюденной также в случае совершения лицом сделки с помощью электронных либо иных технических средств, позволяющих воспроизвести на материальном носителе в неизменном виде содержание сделки, при этом требование о наличии подписи считается выполненным, если использован любой способ, позволяющий достоверно определить лицо, выразившее волю. Законом, иными правовыми актами и соглашением сторон может быть предусмотрен специальный способ достоверного определения лица, выразившего волю.»
>
> «Двусторонние (многосторонние) сделки могут совершаться способами, установленными пунктами 2 и 3 статьи 434 настоящего Кодекса.»

**G2 — Art. 434 p.2**  
https://www.consultant.ru/document/cons_doc_LAW_5142/08b8673b58e230c76f61b3a81736d4b2fd9ea3d2/

> «Договор в письменной форме может быть заключен путем составления одного документа (в том числе электронного), подписанного сторонами, или обмена письмами, телеграммами, электронными документами либо иными данными в соответствии с правилами абзаца второго пункта 1 статьи 160 настоящего Кодекса.»

**G3 — Art. 434.1 p.4** (product rationale for isolating `internal` comments; FR-38)  
https://www.consultant.ru/document/cons_doc_LAW_5142/f5e55adcc2ef06ee9e5b7f57f0f3ca3d2ea8825c/

> «Если в ходе переговоров о заключении договора сторона получает информацию, которая передается ей другой стороной в качестве конфиденциальной, она обязана не раскрывать эту информацию и не использовать ее ненадлежащим образом для своих целей независимо от того, будет ли заключен договор. При нарушении этой обязанности она должна возместить другой стороне убытки, причиненные в результате раскрытия конфиденциальной информации или использования ее для своих целей.»

Also: RFC 6455 § 7.4.2 (private WS close codes 4000–4999); PostgreSQL 18 `NOTIFY` payload length.

---

## License

MIT © 2026 d1g-1t
