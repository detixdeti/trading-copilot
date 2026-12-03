.PHONY: setup dev test lint container container-run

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

# Build a Podman/Docker container image
container:
	npm --prefix app/frontend run build
	podman build -t trading-copilot:latest .

# Run the built container (port 8000 → 8000, trader/ mounted read-only)
container-run:
	podman run --rm -it \
		-p 8000:8000 \
		-v "$(PWD)/trader:/app/trader:ro,Z" \
		-v "$(PWD)/app/data:/app/app/data:Z" \
		trading-copilot:latest
