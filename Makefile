.PHONY: install test lint format ci run models prices smoke

install:
	uv sync --python 3.12

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run mypy

format:
	uv run ruff format .

ci:
	uv run ruff format --check .
	uv run ruff check .
	uv run mypy
	uv run pytest

run:
	uv run pramaan run --symbol RELIANCE.NS

models:
	uv run pramaan models

prices:
	uv run python scripts/fetch_model_prices.py

smoke:
	uv run pramaan llm-smoke --role judge
