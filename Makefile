# CAMEPI Makefile
# Project root: /Users/blakenkemngu/Documents/Claude/Projects/CAMEPI Model

PYTHON := python3
MODEL  := -m camepi.cli

.PHONY: test run clean lint install server frontend frontend-build install check

## Run all regression tests
test:
	$(PYTHON) -m pytest tests/ -v

## Run full model pipeline (all scenarios, all bands)
run:
	$(PYTHON) $(MODEL)

## Run single scenario quickly (for development)
run-quick:
	$(PYTHON) $(MODEL) --quick --scenario S0_CMR_baseline

## Start FastAPI backend server (Phase 7+)
server:
	$(PYTHON) -m uvicorn server.app:app --reload --port 8000

## Start frontend dev server (Phase 8+, requires Node.js)
frontend:
	cd frontend && npm run dev

## Build frontend for production
frontend-build:
	cd frontend && npm run build

## Install Python dependencies
install:
	pip3 install -r requirements.txt
	cd frontend && npm ci

## Remove Python bytecode and pytest cache
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true

## Lint with flake8 (install separately: pip3 install flake8)
lint:
	flake8 camepi_model.py calibration_data.py camepi/ server/ tests/ --max-line-length=120 --ignore=E501
	cd frontend && npm run lint

## Run core verification
check: test
	$(PYTHON) -c "from server.app import app; print(app.title)"
	cd frontend && npm run build

## Show calibration report from latest run
calib:
	@ls -t results/*/data/calibration_report.txt 2>/dev/null | head -1 | xargs cat

## Help
help:
	@echo "Available targets:"
	@echo "  make test        — run all regression tests"
	@echo "  make run         — run full model pipeline"
	@echo "  make run-quick   — run S0 central with dt=0.2 (faster)"
	@echo "  make server      — start FastAPI backend"
	@echo "  make frontend    — start React frontend dev server"
	@echo "  make frontend-build — build React frontend"
	@echo "  make install     — install Python dependencies"
	@echo "  make clean       — remove bytecode and cache"
	@echo "  make lint        — lint Python code"
	@echo "  make check       — run tests, app smoke import, and frontend build"
	@echo "  make calib       — show latest calibration report"
