# ---- RedlineRoom -----------------------------------------------------------
SHELL := /usr/bin/env bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

PROJECT      ?= redlineroom
ENV_FILE     ?= .env
-include $(ENV_FILE)
export COMPOSE_PROJECT_NAME ?= $(PROJECT)

POSTGRES_HOST_PORT ?= 55488
PROXY_HOST_PORT    ?= 8188
APP1_HOST_PORT     ?= 8181
APP2_HOST_PORT     ?= 8182

# Strip host POSTGRES_*/DATABASE_URL so other portfolio projects cannot poison interpolation.
COMPOSE := env -u POSTGRES_USER -u POSTGRES_PASSWORD -u POSTGRES_DB -u DATABASE_URL \
	docker compose --env-file $(ENV_FILE)

.PHONY: help setup check-deps env keys check-ports build up wait migrate seed urls down logs ps \
	restart test lint fmt typecheck build-local clean

help: ## List targets
	@awk 'BEGIN{FS=":.*##"} /^[a-zA-Z_-]+:.*##/{printf "  \033[36m%-14s\033[0m %s\n",$$1,$$2}' $(MAKEFILE_LIST)

setup: check-deps env check-ports build keys up wait migrate seed urls ## Full bootstrap after clone

check-deps: ## Verify docker + compose v2
	@command -v docker >/dev/null || { echo "ERROR: docker not installed"; exit 1; }
	@docker info >/dev/null 2>&1 || { echo "ERROR: docker daemon unavailable"; exit 1; }
	@docker compose version >/dev/null 2>&1 || { echo "ERROR: need docker compose v2"; exit 1; }

env: ## Create .env from example (keys filled by `make keys` after image build)
	@if [ ! -f $(ENV_FILE) ]; then cp .env.example $(ENV_FILE); echo ".env created from .env.example"; else echo ".env already exists"; fi
	@grep -q '^RR_POSTGRES_USER=' $(ENV_FILE) || { echo "ERROR: $(ENV_FILE) missing RR_POSTGRES_*; recreate from .env.example"; exit 1; }

keys: ## Generate PASETO keys into .env if placeholders remain (uses app image; no host uv required)
	@if [ ! -f $(ENV_FILE) ]; then cp .env.example $(ENV_FILE); fi
	@if grep -q 'REPLACE_WITH_PASETO' $(ENV_FILE) 2>/dev/null; then \
	  echo "Generating PASETO keys via app image..."; \
	  KEYS=$$($(COMPOSE) run --rm --no-deps app1 redline-room keys generate); \
	  PUB=$$(echo "$$KEYS" | sed -n 's/^PASETO_PUBLIC_KEY=//p'); \
	  SEC=$$(echo "$$KEYS" | sed -n 's/^PASETO_SECRET_KEY=//p'); \
	  if [ -z "$$PUB" ] || [ -z "$$SEC" ]; then echo "ERROR: failed to generate PASETO keys"; echo "$$KEYS"; exit 1; fi; \
	  sed -i "s|REPLACE_WITH_PASETO_PUBLIC_KEY|$$PUB|" $(ENV_FILE); \
	  sed -i "s|REPLACE_WITH_PASETO_SECRET_KEY|$$SEC|" $(ENV_FILE); \
	  echo "PASETO keys written to $(ENV_FILE)"; \
	else echo "PASETO keys already set"; fi

check-ports: ## Ensure host ports are free (or owned by this compose project)
	@for p in $(POSTGRES_HOST_PORT) $(PROXY_HOST_PORT) $(APP1_HOST_PORT) $(APP2_HOST_PORT); do \
	  if (exec 3<>/dev/tcp/127.0.0.1/$$p) 2>/dev/null; then \
	    if ! $(COMPOSE) ps --format '{{.Publishers}}' 2>/dev/null | grep -q ":$$p->"; then \
	      echo "ERROR: port $$p is in use. Free it or change *_HOST_PORT in .env"; exit 1; \
	    fi; \
	  fi; \
	done; echo "Ports free"

build: ## Build app images
	$(COMPOSE) build

up: ## Start stack detached
	$(COMPOSE) up -d

wait: ## Wait until proxy /healthz responds
	@for i in $$(seq 1 60); do \
	  curl -fsS http://127.0.0.1:$(PROXY_HOST_PORT)/healthz >/dev/null 2>&1 && { echo "Proxy healthy"; exit 0; }; \
	  sleep 2; \
	done; \
	echo "ERROR: proxy did not become healthy in 120s"; $(COMPOSE) ps; $(COMPOSE) logs --tail=80; exit 1

migrate: ## Apply alembic migrations
	$(COMPOSE) exec -T app1 redline-room migrate

seed: ## Seed demo room (ENV=dev)
	@$(COMPOSE) exec -T app1 redline-room seed-demo --seed 42

urls: ## Print service URLs
	@echo "Proxy:    http://127.0.0.1:$(PROXY_HOST_PORT)"
	@echo "Readyz:   http://127.0.0.1:$(PROXY_HOST_PORT)/readyz"
	@echo "Docs:     http://127.0.0.1:$(PROXY_HOST_PORT)/docs"
	@echo "Demo:     http://127.0.0.1:$(PROXY_HOST_PORT)/demo/"
	@echo "App1:     http://127.0.0.1:$(APP1_HOST_PORT)"
	@echo "App2:     http://127.0.0.1:$(APP2_HOST_PORT)"
	@echo "Postgres: 127.0.0.1:$(POSTGRES_HOST_PORT)"

down: ## Stop stack (keep volumes)
	$(COMPOSE) down

restart: ## Restart app instances
	$(COMPOSE) restart app1 app2 proxy

logs: ## Tail logs (make logs s=app1)
	$(COMPOSE) logs -f --tail=200 $(s)

ps: ## Service status
	$(COMPOSE) ps

test: ## pytest on host (needs Docker for testcontainers)
	uv run pytest -q

lint: ## ruff check + format --check
	uv run ruff check . && uv run ruff format --check .

fmt: ## ruff format + fix
	uv run ruff format . && uv run ruff check --fix .

typecheck: ## mypy strict
	uv run mypy

build-local: ## uv sync on host
	uv sync --all-extras

clean: ## Remove containers, volumes, local images for this project
	$(COMPOSE) down -v --remove-orphans --rmi local
