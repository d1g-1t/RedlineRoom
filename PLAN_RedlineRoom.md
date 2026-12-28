# PLAN: RedlineRoom — реализация по TZ_RedlineRoom.md

**Дата плана:** 2026-10-20 (МСК).  
**Обновлён:** 2026-10-20 — зафиксированы решения владельца (D1–D12), открытых вопросов = 0.  
**Источник:** `TZ_RedlineRoom.md` v1.0.  
**Исполнитель:** Auto (`ispolnitel`), без вопросов к исполнителю.  
**Режим git:** только `main`; коммиты / push / ветки / PR / Actions-запуски — **не делать** (владелец).

---

## 0. Классификация проекта

| Параметр | Значение |
|---|---|
| Тип | **Новый проект с нуля** |
| Папка | `/home/notebook/dev/dev_новые_проекты/RedlineRoom/` |
| Содержимое на дату плана | только `TZ_RedlineRoom.md` (+ этот `PLAN_*.md`) |
| Git | `NO_GIT` — `git init` делает владелец |
| Ветка | только `main` (после init владельцем) |
| Расхождения «ТЗ → факт» | нет (кода нет) |

**Сверка соседних проектов (портфолио `/home/notebook/dev/dev_новые_проекты`):**

| Уже показано в портфолио | В RedlineRoom |
|---|---|
| Celery + Redis (AntimonopolyOS, CaseLedger, DisputeLifecycle, CounselLedger, MyArbitrBridge, SecureDocumentationVault, …) | **Запрещено** (§ 0 п. 9, AC-11). Фон — lifespan + `pg_try_advisory_lock`; fan-out — Postgres `LISTEN/NOTIFY` |
| Движок процессуальных сроков (ArbiterForge, DisputeLifecycle, CaseLedger, …) | **Не делать** |
| Хэш-цепочка аудита (DisputeLifecycle, CounterpartyDD, CounselLedger, …) | `room_events` append-only **без** хэш-цепочки (FR-42) |
| Слой ретраев / circuit breaker (MyArbitrBridge) | **Не делать** |
| DocCycle-AI (жизненный цикл договора) | В каталоге портфолио папки DocCycle нет; домен RedlineRoom — **realtime-редактирование текста**, не статусы/сроки (§ 1.4) |
| WebSocket / CRDT / pycrdt / Yjs | **Ни в одном README соседей не найдено** — уникальный сигнал портфолио |
| PASETO | Портфолио чаще `v4.local`; здесь **`v4.public` (Ed25519)** по § 6.8 — допустимое отличие, не дубль домена |

Дублирования домена/запрещённых приёмов нет. Общий пакет не требуется.

---

## Решения владельца (зафиксированы)

Делегирование владельца (2026-10-20): *«Выбери сам best practice реализацию и ответы на все вопросы»*.  
Ниже — **окончательные** ответы. Исполнителю Auto **запрещено** задавать вопросы; при блокере — только стоп-код из § 11 с кратким фактом в отчёте.

### A. Вопросы ТЗ § 13.4

| ID | Вопрос | Решение | Обоснование (1 предложение) |
|---|---|---|---|
| **D1** | Браузерный демо-клиент (FR-44)? | **Сделать обязательным артефактом Part 11:** `static/demo/index.html` + `docs/demo.md` с pin версий Yjs / y-websocket с npm на день реализации. Приёмка **AC-1…AC-14 не зависит** от работы демо в браузере (тесты — только Python-клиенты). | Портфолио-сигнал realtime/CRDT сильнее со статическим демо; FR-44 прямо допускает CDN-страницу без Node в CI. |
| **D2** | Suggester: структура как предложения? | **Да для insert/delete пункта** строго по FR-17(д): `suggested.op="ins"` (новый) и `suggested.op="del"` (существующий). **Нет для перестановки/reorder** — reorder только `editor`/`owner` прямой правкой Array (вне MVP-предложений). Прямое удаление пункта suggester → отказ (краевой 6). | Сохраняет инвариант `accepted_view` для контрагента и не расширяет ТЗ выдуманным `suggested.op="move"`. |
| **D3** | Approval при pending suggestions? | **Жёсткий запрет FR-31:** 409 `version_has_pending_suggestions`; `approvable` только при `pending_suggestions == 0`. | Согласование «грязного» текста с track-changes разрушает смысл content-hash для LegalTech. |
| **D4** | Экспорт `internal` своей стороны? | **Оставить `include_internal` (default `false`)** по FR-41: без флага — только `shared`; с `true` — ещё `internal` стороны вызывающего. | Default защищает переговоры (G3-продуктовая изоляция); флаг нужен своей стороне для внутреннего пакета без расширения сверх ТЗ. |
| **D5** | Цели бенча и железо? | **Цели § 5.T без изменений** (20×5/с, p95 delivery ≤ 100 мс, p95 guard ≤ 5 мс). Прогон на машине исполнителя; в README — таблица факта + краткая строка железа (`uname -m`, модель CPU). **Не** fail CI / не AC-gate (FR-47). | ТЗ уже задало цели как ориентир отчёта, не как юридический/релизный порог. |
| **D6** | ECMA-376 (X1)? | **Реализовать экспорт по списку элементов X1** (`w:ins`, `w:del`, `w:delText`, `w:id`/`w:author`/`w:date`, commentRange*, `comments.xml`) в `export/ooxml.py`. При Part 10: один раз попытаться открыть официальный ECMA-376 Part 1 (ecma-international.org); если разделы найдены — цитировать в `docs/docx_export.md`; если нет — документ пометить **`[не проверено]`** и **продолжить без остановки**. **СТОП-ФОРМАТ** — только если понадобится OOXML-поведение **вне** перечня X1. README: не заявлять полную совместимость с Word. | Закрывает развилку «спросить владельца»; минимальный X1-набор достаточен для FR-41/AC-9 без расширения ТЗ. |

### B. Технические развилки плана (зафиксированы)

| ID | Развилка | Решение | Обоснование |
|---|---|---|---|
| **D7** | Образ Postgres | Pin **`postgres:18.6`** в `compose.yaml` и testcontainers image name. | Воспроизводимость; 18.6 доступен на Docker Hub на дату плана. |
| **D8** | Proxy Caddy vs nginx | Только **`caddy:2.11.7-alpine`** + `Caddyfile` (round-robin app1/app2, WebSocket). | Проще конфиг WS upgrade; версия уже сверена. |
| **D9** | `users.email`: citext vs lower-index | **`VARCHAR` + UNIQUE INDEX на `lower(email)`** (без расширения citext). | Меньше зависимостей от Postgres extensions; поведение эквивалентно для MVP. |
| **D10** | Расхождение ручной § 9 | Считать **дефектом реализации**; чинить в текущей Part. Не задавать вопросов. Эскалация владельцу — только через стоп-код. | Владелец делегировал выбор; план должен быть самодостаточен. |
| **D11** | StickyIndex + emoji (край 13) | Зафиксировать **фактическое** поведение pycrdt 0.14.10 тестом + строкой в README Limitations. Блокирующее расхождение с контрактом ТЗ → **СТОП-МАНИФЕСТ** (не вопрос). | Известная зона yrs/UTF; портфолио честнее документирует, чем «угадывает». |
| **D12** | Совместимость demo с y-websocket JS | Демо — best-effort; при несовместимости CDN-клиента с сервером — описать в `docs/demo.md` Limitations; **не** чинить собственным кодеком y-sync (X2). Python-тесты остаются источником истины. | FR-44 и X2 уже пометили JS-совместимость необязательной. |

**Открытых вопросов исполнителю: 0.**  
Незакоммиченных чужих манифестов нет (проекта ещё нет).

---

## Стек и версии (сверка PyPI / Docker Hub, 2026-10-20)

Фиксировать ranges в `pyproject.toml`, точные версии — в `uv.lock` после `uv lock`.

### Runtime (совпадает с § 6.5 ТЗ; дельты PyPI ниже)

| Пакет | Версия на PyPI 20.10.2026 | Ограничение в `pyproject.toml` | Примечание |
|---|---|---|---|
| fastapi | **0.151.0** | `>=0.151,<0.152` | OK; breaking: явный JSON `null` ≠ omit (release notes 0.151.0) |
| pydantic | **2.14.1** | `>=2.14,<3` | OK |
| pydantic-settings | **2.16.1** (в таблице ТЗ было 2.16.0) | `>=2.16,<3` | В пределах range |
| sqlalchemy[asyncio] | **2.1.5** | `>=2.1.5,<2.2` | OK |
| asyncpg | **0.32.0** | `>=0.32,<0.33` | OK |
| alembic | **1.20.0** | `>=1.20,<2` | OK |
| granian | **2.8.5** (ТЗ: 2.8.4) | `>=2.8,<3` | В пределах range |
| pycrdt | **0.14.10** | `>=0.14.10,<0.15` | API `StickyIndex.get_index`, `create_sync_message`, `handle_sync_message`, `merge_updates`, `Awareness` — подтверждены [API reference](https://y-crdt.github.io/pycrdt/api_reference/) |
| anyio | **4.15.1** | `>=4.15,<5` | OK |
| pyseto | **1.10.0** | `>=1.10,<2` | PASETO v4.public |
| python-docx | **1.2.0** | `>=1.2,<2` | OK |
| lxml | **6.1.3** | `>=6.1,<7` | OK |
| diff-match-patch | **20241021** | `==20241021` | OK |
| structlog | **26.1.0** | `>=26.1` | OK |
| opentelemetry-sdk | **1.45.1** | `>=1.45,<2` | OK |
| opentelemetry-instrumentation-fastapi | **0.66b1** | `==0.66b1` | OK |
| opentelemetry-instrumentation-sqlalchemy | **0.66b1** | `==0.66b1` | Сверено при планировании |
| opentelemetry-instrumentation-asyncpg | **0.66b1** | `==0.66b1` | Сверено при планировании |

### Dev

pytest 9.1.1, pytest-asyncio 1.4.0, pytest-cov 7.1.0, hypothesis 6.170.5, testcontainers 4.15.0 (`testcontainers.community.postgres` per ТЗ), httpx 0.28.1, websockets 17.3, uvicorn 0.54.0, syrupy 6.1.1, ruff 0.17.1, mypy 2.4.0 — все совпали с § 6.5 на PyPI 20.10.2026.

### Образы Docker (зафиксировать в `compose.yaml`)

| Сервис | Образ | Источник сверки |
|---|---|---|
| Postgres | **`postgres:18.6`** (D7) | Docker Hub, 2026-10; ТЗ § 5 T1 / § 6.5 |
| App | multi-stage из локального `Dockerfile` (uv) | — |
| Proxy | **`caddy:2.11.7-alpine`** (D8) | Docker Hub 2026-10-06; round-robin + WebSocket upgrade |

**Не зависимости:** pycrdt-websocket, pycrdt-store, Celery, Redis, python-jose, OT-библиотеки.

**Python:** `requires-python = ">=3.13"`; ruff `target-version = "py314"`; mypy `python_version = "3.14"`.  
**uv:** ≥ 0.13.

**pycrdt API (обязательство X2):** использовать только функции из lock-версии; при расхождении сигнатур с ТЗ → **СТОП-МАНИФЕСТ**. Наблюдение ТЗ: атрибуты format из `Text.diff()` — float → поля `ins`/`del` только **строки**.

---

## Порядок частей (строго)

`01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09 → 10 → 11`

Каждая часть: зелёные `uv run pytest` (доступный набор), `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` перед переходом дальше.  
Оценка суммарно ≫ 15 файлов / ≫ 600 строк → разбиение обязательно (уже задано ТЗ § 12).

Правовые цитаты и числа — **только** из § 5 ТЗ; иначе `[не проверено]` / **СТОП-ПРАВО** / **СТОП-МАНИФЕСТ**.

---

# Part 01 — Каркас и инфраструктура

**Цель:** пакет, настройки, app lifespan-заготовка, healthz, testcontainer smoke.  
**Приёмка части:** smoke, ruff, mypy.

### Манифест Part 01

| Файл | Действие | ~строк |
|---|---|---|
| `pyproject.toml` | создать (hatchling, src-layout, deps § 6.5, ruff/mypy/pytest/coverage/hypothesis profiles, entry `redline-room`) | ~180 |
| `uv.lock` | создать (`uv lock`) | — |
| `.gitignore` | создать (Python/uv/IDE/`.env`, не `.env.example`) | ~40 |
| `.env.example` | создать (учебные ключи-плейсхолдеры, DATABASE_URL, ALLOWED_ORIGINS, ENV=dev, instance id) | ~40 |
| `LICENSE` | создать MIT © 2026 d1g-1t | ~20 |
| `src/redline_room/__init__.py` | создать | ~5 |
| `src/redline_room/__main__.py` | создать | ~5 |
| `src/redline_room/cli.py` | создать (argparse: `serve`/`migrate`/`keys`/`seed-demo`/`bench` — заглушки кроме keys generate stub) | ~80 |
| `src/redline_room/config.py` | создать Settings pydantic-settings, все ключи § 5.T | ~120 |
| `src/redline_room/app.py` | создать `create_app()`, lifespan stub, router health | ~80 |
| `src/redline_room/logging_setup.py` | создать structlog JSON | ~50 |
| `src/redline_room/otel_setup.py` | создать OTel SDK bootstrap (no-op exporter по умолчанию) | ~60 |
| `src/redline_room/api/routers/health.py` | создать `GET /healthz` → 200 | ~25 |
| `tests/conftest.py` | создать session Postgres testcontainer, asyncio auto, Clock fixture | ~120 |
| `tests/test_smoke.py` | создать healthz + settings load | ~40 |
| `Makefile` | создать (`test`, `lint`, `fmt`, `typecheck`, `ci`) | ~40 |
| **Итого Part 01** | | **~15 файлов, ~905 строк** |

### Todo Part 01

1. Инициализировать uv-проект, ranges из таблицы стека → проверка: `uv lock && uv sync`.
2. Settings со всеми параметрами § 5.T (имена как в таблице ТЗ) → `uv run python -c "from redline_room.config import Settings; Settings()"`.
3. `create_app` + `/healthz` → `uv run pytest tests/test_smoke.py -q`.
4. Ruff/mypy конфиг → `uv run ruff check . && uv run ruff format --check . && uv run mypy`.
5. Testcontainer Postgres поднимается в session → наблюдение: один контейнер на сессию тестов.

### Тесты Part 01

- Новые: `tests/test_smoke.py`.
- Обязательные: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`, `make test` / `make lint` после появления Makefile.

### Что НЕ делать в Part 01

Модели БД, WS, бизнес-логика, коммиты, Redis/Celery.

---

# Part 02 — БД, миграции, репозитории

**Цель:** все таблицы § 7.1, триггеры append-only/compaction, Alembic, репозитории.  
**Приёмка:** AC-5, § 7.1.

### Манифест Part 02

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/db/engine.py` | создать async engine/session | ~60 |
| `src/redline_room/db/models.py` | создать все ORM-модели § 7.1 | ~350 |
| `src/redline_room/db/repositories/rooms.py` | создать | ~80 |
| `src/redline_room/db/repositories/members.py` | создать | ~80 |
| `src/redline_room/db/repositories/updates.py` | создать | ~70 |
| `src/redline_room/db/repositories/snapshots.py` | создать | ~50 |
| `src/redline_room/db/repositories/versions.py` | создать | ~70 |
| `src/redline_room/db/repositories/comments.py` | создать | ~80 |
| `src/redline_room/db/repositories/events.py` | создать | ~50 |
| `src/redline_room/db/repositories/tickets.py` | создать | ~50 |
| `src/redline_room/db/repositories/__init__.py` | создать | ~10 |
| `alembic.ini` | создать | ~40 |
| `migrations/env.py` | создать | ~80 |
| `migrations/versions/0001_initial.py` | создать (таблицы + триггеры + CHECK/UNIQUE/FK) | ~400 |
| `tests/db/test_constraints.py` | создать | ~150 |
| `tests/db/test_triggers.py` | создать | ~120 |
| `tests/db/test_migrations.py` | создать upgrade→downgrade→upgrade | ~60 |
| **Итого Part 02** | | **~17 файлов, ~1800 строк** |

**PK:** `uuid` + `server_default=text("uuidv7()")` (Postgres 18).  
**users.email (D9):** `VARCHAR` + UNIQUE INDEX `lower(email)` — без citext.  
**Триггеры:** запрет UPDATE/DELETE на `room_events`, `versions`; на `room_updates` UPDATE запрещён, DELETE только при `SET LOCAL redline.compaction = 'on'`.

### Todo Part 02

1. Модели 1:1 с § 7.1 → проверка: импорт metadata.
2. Миграция + триггеры → `uv run alembic upgrade head && uv run alembic check`.
3. Тесты constraints/triggers/migrations → `uv run pytest tests/db -q`.
4. Round-trip migrate → `uv run pytest tests/db/test_migrations.py -q` (AC-5).

### Ручная проверка

`uv run alembic upgrade head` на testcontainer/локальном Postgres 18 — без ошибок.

---

# Part 03 — Doc-ядро (чистые функции)

**Цель:** схема Y.Doc FR-7, views FR-10, suggestions FR-11/12, anchors, property-тесты FR-46 (ядро без сети).  
**Приёмка:** FR-7–FR-12, FR-46 (doc-часть).

### Манифест Part 03

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/doc/schema.py` | создать `validate_schema`, SchemaIssue | ~200 |
| `src/redline_room/doc/views.py` | создать accepted/proposed/suggestions/canonical/content_sha256 | ~220 |
| `src/redline_room/doc/suggestions.py` | создать `resolve_suggestion`, batch helpers | ~180 |
| `src/redline_room/doc/anchors.py` | создать sticky encode/decode/resolve | ~100 |
| `src/redline_room/doc/types.py` | создать ClauseView, Suggestion, MemberContext stubs if needed | ~80 |
| `src/redline_room/doc/__init__.py` | создать публичный контракт § 7.5 | ~30 |
| `tests/doc/test_schema.py` | создать | ~150 |
| `tests/doc/test_views.py` | создать (+ syrupy hash) | ~180 |
| `tests/doc/test_suggestions.py` | создать (края 2, 3) | ~160 |
| `tests/doc/test_properties.py` | создать hypothesis stateful | ~250 |
| **Итого Part 03** | | **~10 файлов, ~1550 строк** |

**Канон (дословно § 5.T):**  
`json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))`, UTF-8, NFC, `\r\n`/`\r` → `\n`.

**Контракт § 7.5** — реализовать сигнатуры дословно.

### Todo Part 03

1. schema FR-7/9 → `uv run pytest tests/doc/test_schema.py -q`.
2. views + canonical → `uv run pytest tests/doc/test_views.py -q`.
3. accept/reject → `uv run pytest tests/doc/test_suggestions.py -q`.
4. hypothesis → `uv run pytest tests/doc/test_properties.py -q --hypothesis-profile=ci`.

### Покрытие

`doc/` — цель 100 % строк/ветвей (AC-4 / § 8.4); наращивать по мере Parts.

---

# Part 04 — UpdateGuard

**Цель:** серверная авторизация обновлений FR-15–FR-19.  
**Приёмка:** FR-15–FR-19, AC-6 (guard).

### Манифест Part 04

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/sync/guard.py` | создать `UpdateGuard.check` | ~350 |
| `src/redline_room/sync/member_context.py` | создать MemberContext | ~40 |
| `tests/support/suggest_editor.py` | создать эталонный suggest-mode редактор | ~200 |
| `tests/sync/test_guard.py` | создать таблица роль×правка + hypothesis | ~350 |
| `tests/sync/__init__.py` / `tests/support/__init__.py` | создать | ~2+2 |
| **Итого Part 04** | | **~6 файлов, ~945 строк** |

Алгоритм FR-15 дословно: size → copy Doc → schema → rights via before/after views → apply or reject.  
Suggester: FR-17 (а)–(д) + **D2** (ins/del структурные; **без** reorder); clock skew `SUGGESTION_CLOCK_SKEW` = 5 мин.

### Todo Part 04

1. Guard таблица → `uv run pytest tests/sync/test_guard.py -q -k "table or parametrize"`.
2. Hypothesis suggester → `uv run pytest tests/sync/test_guard.py -q --hypothesis-profile=ci` (≥ 1000 примеров guard — AC-6).
3. Покрытие `sync/guard.py` 100 %.

### СТОП

Расхождение API pycrdt (нет apply на копии / иное поведение атрибутов) → **СТОП-МАНИФЕСТ**.

---

# Part 05 — Auth и REST-основа

**Цель:** PASETO, rooms/members/invitations/tickets/dev, problem+json, `/readyz`.  
**Приёмка:** FR-1–FR-6, FR-21 (REST-часть тикетов).

### Манифест Part 05

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/auth/paseto.py` | создать v4.public issue/verify | ~100 |
| `src/redline_room/auth/tickets.py` | создать issue/consume (SHA-256, DELETE RETURNING) | ~80 |
| `src/redline_room/auth/deps.py` | создать current_user, require_role | ~80 |
| `src/redline_room/api/errors.py` | создать RFC 9457 problem+json | ~100 |
| `src/redline_room/api/schemas/*.py` | создать pydantic schemas rooms/members/… | ~250 |
| `src/redline_room/api/routers/rooms.py` | создать FR-1,5,6 | ~150 |
| `src/redline_room/api/routers/members.py` | создать FR-3,4 | ~120 |
| `src/redline_room/api/routers/invitations.py` | создать FR-2 | ~100 |
| `src/redline_room/api/routers/tickets.py` | создать POST ws-tickets | ~60 |
| `src/redline_room/api/routers/dev.py` | создать POST /dev/token только ENV=dev | ~40 |
| `src/redline_room/api/routers/health.py` | расширить `/readyz` (БД; LISTEN stub ok/fail) | ~40 |
| `src/redline_room/legal/notices.py` | создать тексты FR-36/FR-38 + rule_ref G1–G3 | ~80 |
| `tests/auth/test_tickets.py` | создать (частично REST) | ~100 |
| `tests/api/test_rooms.py` | создать | ~200 |
| `tests/api/test_members.py` | создать | ~150 |
| `tests/api/test_invitations.py` | создать | ~120 |
| `tests/api/test_dev_token.py` | создать | ~40 |
| **Итого Part 05** | | **~17 файлов, ~1810 строк** |

**PASETO:** claims `sub,aud,exp,iat,jti`; `aud="redline-room-api"`; TTL `REST_TOKEN_TTL` = 15 мин.  
**Приглашения:** TTL ≤ 7 суток; в БД только SHA-256 токена; повтор accept → 410.  
**Неучастник:** 404 (FR-6).  
**last_owner:** 409 (FR-4).

Тексты G1–G3 в `notices.py` — **дословно из § 5**; использование только предупреждения, не юр. решения.

### Todo Part 05

1. Keys CLI `redline-room keys generate` → печатает пару для `.env.example` workflow.
2. CRUD rooms/invites/members → `uv run pytest tests/api tests/auth -q`.
3. `/dev/token` отсутствует при ENV≠dev → тест.
4. problem+json поля `type,title,status,code,detail,request_id`.

---

# Part 06 — Sync WebSocket (один инстанс)

**Цель:** y-sync FR-14, Room/Hub in-memory, limits, awareness, WS tickets, reconnect.  
**Приёмка:** FR-14, FR-20, FR-21, FR-23.

### Манифест Part 06

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/sync/protocol.py` | thin wrappers поверх pycrdt X2 | ~80 |
| `src/redline_room/sync/limits.py` | token bucket, queues | ~100 |
| `src/redline_room/sync/room.py` | Room: doc, connections, awareness rewrite | ~250 |
| `src/redline_room/sync/hub.py` | RoomHub load/unload (пока без NOTIFY) | ~200 |
| `src/redline_room/api/ws/sync.py` | endpoint `/ws/rooms/{id}` | ~180 |
| `tests/support/client.py` | эталонный Python-клиент § 7.4 | ~250 |
| `tests/support/live_app.py` | uvicorn Server fixture | ~120 |
| `tests/sync/test_protocol.py` | создать | ~150 |
| `tests/sync/test_awareness.py` | создать | ~100 |
| `tests/sync/test_limits.py` | создать | ~120 |
| `tests/sync/test_reconnect.py` | создать | ~120 |
| `tests/auth/test_tickets.py` | дописать WS 4401/одноразовость | ~80 |
| **Итого Part 06** | | **~12 файлов, ~1750 строк** |

**Коды закрытия (§ 5.T / X3):** 4401, 4403, 4408, 4409, 4413, 4429, 1001.  
**Origin:** `ALLOWED_ORIGINS`.  
**Awareness:** сервер перезаписывает `user` (FR-20); timeout 30 с.

Собственный кодек y-sync **запрещён**, если функции pycrdt есть (X2).

### Todo Part 06

1. Handshake step1/step2 → `uv run pytest tests/sync/test_protocol.py -q`.
2. Awareness spoof → `uv run pytest tests/sync/test_awareness.py -q`.
3. Limits 4413/4429/4408 → `uv run pytest tests/sync/test_limits.py -q`.
4. Reconnect S7 → `uv run pytest tests/sync/test_reconnect.py -q`.

---

# Part 07 — Хранение, LISTEN/NOTIFY, компакция, shutdown

**Цель:** FR-24–FR-29, multiinstance, jobs.  
**Приёмка:** FR-24–FR-29, AC-8.

### Манифест Part 07

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/sync/notify.py` | LISTEN/NOTIFY channel `redline_room`, payload `room_id:seq:instance_id` | ~150 |
| `src/redline_room/sync/hub.py` | доработать persist+NOTIFY+apply remote без guard | ~+150 |
| `src/redline_room/jobs/compaction.py` | FR-28 advisory lock | ~120 |
| `src/redline_room/jobs/cleanup.py` | tickets/invitations TTL | ~60 |
| `src/redline_room/jobs/runner.py` | lifespan task group | ~80 |
| `src/redline_room/app.py` | lifespan: db, LISTEN, jobs, SIGTERM FR-29 | ~+80 |
| `tests/storage/test_log_and_snapshots.py` | создать | ~200 |
| `tests/sync/test_multiinstance.py` | создать (два live_app) | ~250 |
| `tests/test_shutdown.py` | создать | ~100 |
| **Итого Part 07** | | **~9 файлов (+правки), ~1190 строк** |

**NOTIFY payload < 8000 байт (T1); тест длины < 200.**  
Remote updates: без повторного guard (FR-26).  
Сходимость FR-27: `accepted_view`/`proposed_view`/`canonical_bytes`.

### Todo Part 07

1. Persist before broadcast → `uv run pytest tests/storage -q`.
2. Multiinstance + lost NOTIFY → `uv run pytest tests/sync/test_multiinstance.py -q -m multiinstance`.
3. Compaction concurrency → storage tests.
4. Shutdown 1001 → `uv run pytest tests/test_shutdown.py -q`.
5. `/readyz` отражает живой LISTEN.

---

# Part 08 — Версии, согласования, suggestions REST

**Цель:** FR-11 REST, FR-30–FR-36.  
**Приёмка:** FR-11, FR-30–FR-36, AC-10 (API notice).

### Манифест Part 08

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/versions/service.py` | snapshot, hash, compare (diff-match-patch) | ~250 |
| `src/redline_room/versions/approvals.py` | approve/revoke, status FR-33 | ~150 |
| `src/redline_room/api/routers/suggestions.py` | accept/reject/batch | ~120 |
| `src/redline_room/api/routers/versions.py` | versions + compare + document | ~150 |
| `src/redline_room/api/routers/approvals.py` | POST/DELETE approvals | ~80 |
| `src/redline_room/api/routers/document.py` | GET document views | ~60 |
| `tests/versions/test_versions.py` | создать | ~280 |
| `tests/api/test_suggestions.py` | создать | ~120 |
| **Итого Part 08** | | **~8 файлов, ~1210 строк** |

**VersionOut.notice** — дословный текст FR-36 (EN):  
«Content hash and approvals record agreement on this text inside RedlineRoom. They are not an electronic signature and do not by themselves conclude the contract.»  
Основание: § 5 G1–G2.

`content_sha256 = sha256(accepted_canonical)` hex.  
`approvable` iff `pending_suggestions == 0` (**D3** / FR-31 — без исключений).

### Todo Part 08

1. Create version + hash → pytest versions.
2. hash_mismatch / pending → 409.
3. agreed + document_changed → `current_matches_agreed=false`.
4. integrity error 500 + event.
5. Notice string present in API.

---

# Part 09 — Комментарии и events WS

**Цель:** FR-22, FR-37–FR-40, AC-7.  
**Приёмка:** матрица видимости S4.

### Манифест Part 09

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/comments/service.py` | visibility, threads, resolve, soft delete | ~250 |
| `src/redline_room/api/routers/comments.py` | CRUD + resolve | ~150 |
| `src/redline_room/api/ws/events.py` | `/ws/rooms/{id}/events`, pydantic event models | ~180 |
| `src/redline_room/api/routers/events.py` | GET room_events (owner) | ~60 |
| `docs/events.schema.json` | создать JSON Schema событий | ~120 |
| `tests/comments/test_visibility.py` | матрица путь×сторона | ~250 |
| `tests/comments/test_anchors.py` | orphaned, unicode край 7,13 | ~150 |
| `tests/api/test_comments.py` | создать | ~120 |
| `tests/sync/test_events_ws.py` | создать | ~100 |
| **Итого Part 09** | | **~9 файлов, ~1380 строк** |

Комментарии **только Postgres**, не Y.Doc.  
`internal` → 404 для чужой стороны на всех путях (FR-38, G3 — продуктовое обоснование, не квалификация тайны).

### Todo Part 09

1. Visibility matrix → `uv run pytest tests/comments/test_visibility.py -q` (AC-7).
2. Anchors sticky → anchors tests.
3. Events WS filtering → events tests.
4. Лимиты body/quote § 5.T.

---

# Part 10 — Импорт / экспорт DOCX

**Цель:** FR-13, FR-41, AC-9, AC-10 (DOCX).  
**Приёмка:** ooxml только в `export/ooxml.py`; `docs/docx_export.md` — цитаты ECMA-376 **или** явная пометка `[не проверено]` по **D6** (без вопросов).

### Манифест Part 10

| Файл | Действие | ~строк |
|---|---|---|
| `src/redline_room/export/ooxml.py` | **единственное** место элементов X1 (`w:ins`/`w:del`/…) | ~300 |
| `src/redline_room/export/docx_export.py` | clean/redline; `include_internal` default false (**D4**) | ~200 |
| `src/redline_room/export/docx_import.py` | paragraphs → clauses | ~120 |
| `src/redline_room/api/routers/export.py` | GET export.docx | ~80 |
| `src/redline_room/api/routers/import_.py` | POST import | ~80 |
| `fixtures/contracts/supply_synthetic.json` | 12 пунктов, синтетика | ~80 |
| `fixtures/contracts/nda_synthetic.json` | 6 пунктов | ~50 |
| `docs/docx_export.md` | ECMA refs **или** `[не проверено]` (D6); список реализованных элементов X1 | ~80 |
| `tests/export/test_docx.py` | python-docx + lxml + syrupy + FR-36 text | ~200 |
| `tests/export/test_import.py` | JSON/DOCX/limits | ~120 |
| **Итого Part 10** | | **~10 файлов, ~1310 строк** |

Стороны фикстур: «ООО "Альфа-Синтетик"», «АО "Бета-Тест"»; title «Договор поставки (синтетический)» (§ 0 п. 7).

### Todo Part 10

1. Import empty-only → pytest import.
2. Export clean/redline → pytest docx; `rg -n "w:ins|w:del|commentRange" src` только `export/ooxml.py` (AC-9).
3. FR-36 footnote in DOCX.
4. По умолчанию internal не экспортировать; с `include_internal=true` — только сторона вызывающего (**D4**).
5. Попытка цитировать ECMA-376; иначе `[не проверено]` и продолжить (**D6**).

### СТОП

**СТОП-ФОРМАТ** — только если нужно OOXML-поведение **вне перечня X1** (D6). Отсутствие официального PDF ECMA само по себе **не** стоп.

---

# Part 11 — Эксплуатация, CLI, README, ADR, CI-док

**Цель:** compose 2 инстанса, Makefile полный, bench, observability, README EN, ADR, **демо FR-44 (D1)**.  
**Приёмка:** AC-12–AC-14, FR-43–FR-45, FR-47; демо — обязательный файл, но не AC-gate (D1/D12).

### Манифест Part 11

| Файл | Действие | ~строк |
|---|---|---|
| `Dockerfile` | multi-stage uv sync --frozen --no-dev | ~60 |
| `compose.yaml` | **postgres:18.6** (D7), app1:8081, app2:8082, proxy **caddy:2.11.7-alpine**:8080 (D8) | ~120 |
| `Caddyfile` | reverse_proxy round-robin + websocket | ~40 |
| `src/redline_room/cli.py` | довести migrate/serve/seed-demo/bench | ~+100 |
| `src/redline_room/devtools/client.py` | CLI клиент § 9 | ~200 |
| `scripts/bench_room.py` | FR-47; цели **D5** | ~150 |
| `tests/test_observability.py` | spans/metrics/no contract text in logs | ~120 |
| `README.md` | EN по § 13.3 + бенч-таблица + железо (D5) | ~350 |
| `docs/architecture.md` | кратко + mermaid | ~100 |
| `docs/adr/0001-crdt-vs-ot.md` | таблица § 6.2 | ~80 |
| `docs/adr/0002-own-room-hub.md` | § 6.3 | ~60 |
| `docs/adr/0003-no-broker.md` | § 6.7 | ~50 |
| `docs/demo.md` | pin CDN-версий с npm + Limitations JS (D1/D12) | ~40 |
| `static/demo/index.html` | **обязательный** артефакт FR-44 (D1) | ~120 |
| `.github/workflows/ci.yml` | **только документация**; не запускать | ~40 |
| `Makefile` | дополнить compose/bench targets | ~+40 |
| **Итого Part 11** | | **~16 файлов, ~1670 строк** |

### Todo Part 11

1. `docker compose up -d --build` → все healthy (`postgres:18.6`, два app, caddy).
2. Ручная § 9 → зафиксировать вывод в отчёте исполнителя; расхождения чинить как дефект (**D10**).
3. Observability tests → pytest.
4. `rg -n -i "celery|redis|python-jose|pycrdt_websocket|pycrdt_store" src pyproject.toml` пусто (AC-11).
5. Bench по целям **D5** → таблица + строка железа в README (не fail CI).
6. README Limitations § 13.3 п. 7 полностью.
7. Создать `static/demo/index.html` + `docs/demo.md` с pin npm-версий (**D1**); JS-совместимость best-effort (**D12**).

---

## Сводка размера

| Part | ~файлов | ~строк |
|---|---|---|
| 01 | 15 | 905 |
| 02 | 17 | 1800 |
| 03 | 10 | 1550 |
| 04 | 6 | 945 |
| 05 | 17 | 1810 |
| 06 | 12 | 1750 |
| 07 | 9 | 1190 |
| 08 | 8 | 1210 |
| 09 | 9 | 1380 |
| 10 | 10 | 1310 |
| 11 | 16 | 1670 |
| **Всего** | **~129** | **~15520** |

---

## Обязательные команды качества (каждая часть + финал)

```bash
uv run pytest
uv run pytest -m "not containers and not multiinstance"   # быстрый контур при необходимости
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run alembic check   # с Part 02+
make test && make lint # если Makefile уже есть
```

Hypothesis CI: `--hypothesis-profile=ci` (≥ 500 сходимость, ≥ 1000 guard) — AC-6.  
Coverage: `fail_under = 90`; 100 % для `doc/`, `sync/guard.py`, `comments/service.py`, `versions/` — AC-4.

Маркеры: `containers`, `multiinstance`, `slow`, `bench`.  
Данные: только синтетика (§ 8.5): alice/bob/carol `@example.test`.

---

## Ручная проверка (§ 9 ТЗ — дословно по шагам)

```bash
cp .env.example .env
docker compose run --rm app1 redline-room keys generate     # вставить ключи в .env вручную
docker compose up -d --build && docker compose ps           # postgres, app1, app2, proxy — healthy
docker compose exec app1 redline-room migrate
docker compose exec app1 redline-room seed-demo --seed 42   # печатает room_id и токены alice/bob/carol (ENV=dev)

curl -s localhost:8080/readyz                               # {"db":"ok","listen":"ok","migrations":"head"}
http GET :8080/api/v1/rooms/$ROOM/document view==accepted "Authorization:Bearer $ALICE"
# 200 {"clauses":[{"number":1,"heading":"Subject of the contract",...}, ...12]}

uv run python -m redline_room.devtools.client --url ws://localhost:8081 --room $ROOM --token $CAROL --suggest-insert "1:0:Synthetic "
uv run python -m redline_room.devtools.client --url ws://localhost:8082 --room $ROOM --token $BOB --watch
# у Bob появляется suggestion с author=carol, party=supplier

uv run python -m redline_room.devtools.client --url ws://localhost:8081 --room $ROOM --token $CAROL --direct-delete "1:0:5"
# у Carol: update_rejected {"reason":"suggester_changed_accepted_text"}

http POST :8080/api/v1/rooms/$ROOM/versions label=v2 "Authorization:Bearer $BOB"
# 201 {"number":2,"pending_suggestions":1,"approvable":false,...}
http GET ":8080/api/v1/rooms/$ROOM/export.docx?version=current&mode=redline" "Authorization:Bearer $BOB" > redline.docx
# открыть redline.docx в LibreOffice/Word: видна вставка Carol как исправление и shared-комментарии; internal-комментариев стороны buyer нет при include_internal=false

uv run redline-room bench --url ws://localhost:8080 --clients 20 --rate 5 --duration 30
# печатает p50/p95/p99 доставки и p95 guard
```

Несовпадение с ожидаемым → **дефект**, чинить на месте (**D10**). Эскалация — только стоп-код § 11.

---

## README (EN) — обязательное содержание (§ 13.3)

1. Problem: emailing redlined DOCX; one-sentence what RedlineRoom does (+ screenshot/GIF демо FR-44, если снят; иначе ссылка на `static/demo/`).
2. Architecture: mermaid flowchart + guard sequence from § 6.1; `erDiagram` data model.
3. Key decisions: CRDT vs OT → ADR 0001; own RoomHub → ADR 0002; LISTEN/NOTIFY not Redis → ADR 0003; comments outside CRDT; approvals bound to hash.
4. Track-changes model: `ins`/`del`, accepted vs proposed, guard invariant.
5. Quickstart (§ 9), API overview, WS close codes.
6. Testing + benchmark results table.
7. **Limitations (обязательно):** не ЭП / не заключение договора (G1–G2); нет E2E encryption by design; plain clauses only; DOCX Word compatibility not guaranteed; no offline; demo CDN; not legal advice.
8. Legal basis: G1–G3 со ссылками consultant.ru (ред. 10.06.2026, проверено 20.10.2026); RFC 6455; PostgreSQL NOTIFY.
9. License: MIT.

Метаданные репо (§ 13.5) — для владельца при публикации; исполнитель не меняет настройки GitHub.

---

## Критерии приёмки (дословно из § 10)

1. **AC-1.** `uv run pytest` зелёный (с Docker), включая `multiinstance`.
2. **AC-2.** `ruff check`, `ruff format --check` — чисто.
3. **AC-3.** `uv run mypy` strict — 0 ошибок; `type: ignore[code]` ≤ 10 с комментарием (pycrdt-типизация).
4. **AC-4.** Покрытие ≥ 90 %, 100 % по модулям § 8.4.
5. **AC-5.** Миграции: upgrade/downgrade/upgrade, `alembic check` чисто.
6. **AC-6.** Property-тесты FR-46 и guard (FR-17) проходят при `--hypothesis-profile=ci` (≥ 500 примеров для сходимости, ≥ 1000 для guard).
7. **AC-7.** Матрица видимости комментариев (S4) — ни одного пути утечки `internal`.
8. **AC-8.** Многоинстансный тест: правки через инстанс 1 и инстанс 2 сходятся; потеря NOTIFY восстанавливается.
9. **AC-9.** Код OOXML только в `export/ooxml.py` (`rg -n "w:ins|w:del|commentRange" src` — только этот файл); `docs/docx_export.md` ссылается на разделы ECMA-376 **или** помечен `[не проверено]` по **D6** (без вопросов владельцу).
10. **AC-10.** Текст FR-36 присутствует в `VersionOut`, DOCX и README.
11. **AC-11.** `rg -n -i "celery|redis|python-jose|pycrdt_websocket|pycrdt_store" src pyproject.toml` — пусто.
12. **AC-12.** `docker compose up` (2 инстанса + proxy) и ручная проверка § 9 воспроизводятся.
13. **AC-13.** README (EN) содержит ADR-ссылки CRDT vs OT и own RoomHub, раздел Limitations (§ 13.3 п. 7), результаты бенча.
14. **AC-14.** В логах тестового прогона нет маркерной строки текста договора/комментария и нет тикетов/токенов.

---

## Что НЕ делать и стоп-коды (§ 11 ТЗ)

**Не делать:**
- Не коммитить, не пушить, не создавать ветки/PR, не трогать Actions/настройки репозитория.
- Не открывать `.env*`, `secrets/`, `prompts/`, реальные договоры и переписку.
- Не называть согласование/хэш «подписью», не добавлять «подписать» в UI/API; не реализовывать ЭП.
- Не хранить internal-комментарии в Y.Doc и не отправлять их в sync-канал.
- Не писать собственный кодек y-sync, если функции pycrdt есть (X2); не форкать pycrdt.
- Не добавлять Redis/Celery/брокер, pycrdt-websocket, pycrdt-store, OT-библиотеки, собственный движок сроков, хэш-цепочку аудита, слой ретраев/circuit breaker.
- Не применять нормы вне § 5.
- Не расширять сверх ТЗ; не ссылаться на несуществующие файлы.

**Стоп-коды:**
- **СТОП-ПРАВО** — нужна норма вне § 5 (ЭП, коммерческая тайна, ПДн в комментариях и т.п.).
- **СТОП-ФОРМАТ** — нужно OOXML-поведение **вне перечня X1** (уточнение **D6**); отсутствие PDF ECMA само по себе не стоп.
- **СТОП-МАНИФЕСТ** — файл вне манифеста; папка не пуста при старте (кроме TZ/PLAN); API pycrdt/FastAPI/SQLAlchemy расходится с ТЗ; блокирующий StickyIndex/emoji (**D11**).
- **СТОП-ВЕРСИЯ** — зависимость вне ограничений § 6.5.
- **СТОП-СЕКРЕТЫ**, **СТОП-ДАННЫЕ**, **СТОП-ИНФРА** — общий регламент портфолио.

---

## Риски и откат (§ 13.1 + планировщик)

| Риск | Митигирование | Откат |
|---|---|---|
| Guard дорог на больших документах | Сравнивать затронутые пункты; кэш accepted; бенч p95 | `MAX_DOC_BYTES`; guard только suggester/commenter |
| Отравленный локальный Doc клиента | Протокол § 7.4; клиент пересоздаёт Doc | 4403 после первого отказа |
| Поведение атрибутов Y.Text на границах | Краевые 2–3 по факту pycrdt 0.14.10; README | СТОП-МАНИФЕСТ |
| Tombstones | Компакция FR-28; документировать | fork from version — вне MVP |
| LISTEN падает | Reconnect + seq catch-up; readyz 503 | — |
| OOXML не открывается в Word | python-docx + ручная § 9; изоляция ooxml.py | только `clean` |
| Утечка internal | Матрица AC-7; вне Y.Doc | — |
| Согласование = «подпись» в восприятии | FR-36 везде | — |
| StickyIndex + emoji (известная зона pycrdt) | Край 13; NFC; тест + README Limitations (**D11**) | СТОП-МАНИФЕСТ при блоке AC |
| pydantic-settings/granian patch newer than TZ table | ranges § 6.5; lock на день сборки | СТОП-ВЕРСИЯ только вне range |

Откат части: удаление её файлов; git-операции — владелец.

---

## Нормы права (только § 5 — для исполнителя)

Использовать **только** G1 (ст. 160 п. 1 абз. 2–3 ГК РФ), G2 (ст. 434 п. 2), G3 (ст. 434.1 п. 4) — цитаты и URL как в ТЗ § 5; ред. от 10.06.2026; проверено 20.10.2026.  
Не использовать: Закон об ЭП, 152-ФЗ, ст. 434.1 пп. 1–3, 5–8, коммерческая тайна → иначе **СТОП-ПРАВО**.

X1 OOXML — реализовать перечень X1; статус в `docs/docx_export.md` = цитаты ECMA **или** `[не проверено]` (**D6**).  
X2 y-sync — эталон pycrdt 0.14.10; JS-demo best-effort (**D12**).  
X3 RFC 6455 § 7.4.2 — private close codes 4000–4999.  
T1 NOTIFY < 8000 bytes.

---

## Инструкция исполнителю (Auto)

1. Работать **строго по Parts 01→11**; не прыгать вперёд.
2. Создавать **только** файлы из манифестов текущей и предыдущих частей.
3. Следовать блоку **«Решения владельца (зафиксированы)»** (D1–D12) без отклонений и без вопросов.
4. После каждой части — полный контур качества (доступные тесты).
5. При любом стоп-коде — остановиться, зафиксировать причину в отчёте (не спрашивать).
6. Не коммитить / не пушить / не открывать секреты / не писать реальные ПДн.
7. API библиотек — по документации версии из `uv.lock`, не по памяти.
8. **Открытых вопросов = 0.** Любая новая развилка решается в пользу текста FR/§ 5 и D1–D12; иначе СТОП-МАНИФЕСТ.

---

*Конец PLAN_RedlineRoom.md*
