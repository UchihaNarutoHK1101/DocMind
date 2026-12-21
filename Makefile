.PHONY: dev local up-db down test test-unit test-int lint fmt migrate eval compare seed

dev:
	docker compose up --build

local:
	docker compose --profile local up --build

up-db:
	docker compose up -d --wait postgres qdrant

down:
	docker compose down

test:
	uv run pytest

test-unit:
	uv run pytest tests/unit

test-int:
	uv run pytest tests/integration

lint:
	uv run ruff check . && uv run ruff format --check . && uv run mypy src

fmt:
	uv run ruff check --fix . && uv run ruff format .

migrate:
	uv run alembic upgrade head

CONFIG ?= hybrid_rerank
eval:
	uv run python eval/run_eval.py --config configs/$(CONFIG).yaml

compare:
	uv run python eval/compare.py

seed:
	uv run python scripts/seed_users.py
