.PHONY: help setup demo repos backfill run reload dashboard reconcile lint format test

help:
	@echo "make setup   Install everything needed for local use"
	@echo "make demo    Run the pipeline on sample data and open the dashboard"
	@echo "make dashboard  Open the dashboard on your own data"
	@echo "make repos   Build a new version of the tracked repository list (LIMIT=50 for a trial)"
	@echo "make backfill  Load about a year of real history (LIMIT=50 for a trial)"
	@echo "make run     Run the daily pipeline (LIMIT=50 for a trial)"
	@echo "make reload RUN_ID=...  Load a saved raw file again"
	@echo "make reconcile  Compare 20 full histories with GitHub's own counts"
	@echo "make lint    Run the code checks"
	@echo "make format  Fix formatting and simple lint problems"
	@echo "make test    Run the tests"

setup:
	uv sync --locked

demo:
	uv run --locked tech-trends demo
	uv run --locked streamlit run dashboard/app.py -- --demo

repos:
	uv run --locked tech-trends repos $(if $(LIMIT),--limit $(LIMIT))

backfill:
	uv run --locked tech-trends run backfill $(if $(LIMIT),--limit $(LIMIT))

run:
	uv run --locked tech-trends run daily $(if $(LIMIT),--limit $(LIMIT))

reload:
	uv run --locked tech-trends reload $(RUN_ID)

dashboard:
	uv run --locked streamlit run dashboard/app.py

reconcile:
	uv run --locked tech-trends reconcile

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

format:
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

test:
	uv run --locked pytest
