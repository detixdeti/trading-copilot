.PHONY: setup dev test lint

setup:
	uv sync --extra dev
	npm --prefix app/frontend install

dev:
	uv run uvicorn app.backend.main:app --reload --port 8000 &
	npm --prefix app/frontend run dev

test:
	uv run pytest tests/app -q
	npm --prefix app/frontend test -- --run

lint:
	uv run ruff check app tests
