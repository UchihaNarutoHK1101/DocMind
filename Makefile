.PHONY: dev local down test lint migrate eval compare seed

dev:
	docker compose up --build

local:
	docker compose --profile local up --build

down:
	docker compose down

test:
	uv run pytest

lint:
	uv run ruff check . && uv run ruff format --check . && uv run mypy src

migrate:
	uv run alembic upgrade head

CONFIG ?= hybrid_rerank
eval:
	uv run python eval/run_eval.py --config configs/$(CONFIG).yaml

compare:
	uv run python eval/compare.py

seed:
	uv run python scripts/seed_users.py
