# ============================================================================
# ChronoForge Development Makefile
# ============================================================================
# Single command to rule them all: `make dev`
# ============================================================================

.PHONY: help dev up down restart logs status health clean \
        build rebuild shell db-shell \
        test lint format typecheck \
        venv install install-api install-workers install-cli install-web install-dev \
        setup reset nuke \
        cli cli-status cli-repos \
        docs docs-build docs-clean install-docs \
        dev-assist dev-assist-down dev-assist-logs dev-assist-status dev-assist-rebuild

# Default target
.DEFAULT_GOAL := help

# Colors for pretty output
CYAN := \033[36m
GREEN := \033[32m
YELLOW := \033[33m
RED := \033[31m
RESET := \033[0m
BOLD := \033[1m

# Project paths
ROOT_DIR := $(shell pwd)
DOCKER_DIR := $(ROOT_DIR)/docker
COMPOSE := docker compose -f $(DOCKER_DIR)/docker-compose.yml
COMPOSE_DEV := docker compose -f $(DOCKER_DIR)/docker-compose.dev.yml

# Python/Poetry settings
VENV_DIR := $(ROOT_DIR)/.venv
PYTHON := $(VENV_DIR)/bin/python
POETRY := poetry
ACTIVATE := source $(VENV_DIR)/bin/activate

# ============================================================================
# MAIN COMMANDS
# ============================================================================

help: ## Show this help message
	@echo ""
	@echo "$(BOLD)ChronoForge Development Commands$(RESET)"
	@echo "=================================="
	@echo ""
	@echo "$(CYAN)Quick Start:$(RESET)"
	@echo "  $(GREEN)make setup$(RESET)      - First-time setup (creates .env, checks prereqs)"
	@echo "  $(GREEN)make install$(RESET)    - Install all dependencies (Python + Node)"
	@echo "  $(GREEN)make dev$(RESET)        - Start entire dev environment (11 services)"
	@echo "  $(GREEN)make dev-assist$(RESET) - Start dev assistant mode (4 services, MCP tools)"
	@echo "  $(GREEN)make down$(RESET)       - Stop everything"
	@echo "  $(GREEN)make docs$(RESET)       - Serve documentation at localhost:8000"
	@echo ""
	@echo "$(CYAN)Onboarding (run in order):$(RESET)"
	@echo "  1. $(GREEN)make setup$(RESET)   - Configure environment"
	@echo "  2. $(GREEN)make install$(RESET) - Install dependencies"
	@echo "  3. $(GREEN)make dev$(RESET)     - Start full stack, OR"
	@echo "     $(GREEN)make dev-assist$(RESET) - Start lightweight MCP stack"
	@echo ""
	@echo "$(CYAN)All Commands:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-18s$(RESET) %s\n", $$1, $$2}'
	@echo ""

dev: _check-env up health ## Start dev environment (main command)
	@echo ""
	@echo "$(GREEN)$(BOLD)ChronoForge is ready!$(RESET)"
	@echo ""
	@echo "$(CYAN)Services:$(RESET)"
	@echo "  Web UI:       http://localhost:3000"
	@echo "  API:          http://localhost:8001"
	@echo "  API Docs:     http://localhost:8001/docs"
	@echo "  Temporal UI:  http://localhost:8080"
	@echo "  MinIO:        http://localhost:9001"
	@echo "  LakeFS:       http://localhost:8000"
	@echo "  Qdrant:       http://localhost:6333/dashboard"
	@echo ""
	@echo "$(CYAN)Quick Commands:$(RESET)"
	@echo "  make logs     - View all logs"
	@echo "  make logs-api - View API logs"
	@echo "  make down     - Stop everything"
	@echo "  make health   - Check service health"
	@echo ""

# ============================================================================
# DOCKER COMMANDS
# ============================================================================

up: ## Start all services in background
	@echo "$(CYAN)Starting ChronoForge services...$(RESET)"
	@$(COMPOSE) -f $(DOCKER_DIR)/docker-compose.override.yml up -d
	@echo "$(GREEN)Services starting. Run 'make health' to check status.$(RESET)"

down: ## Stop all services
	@echo "$(CYAN)Stopping ChronoForge services...$(RESET)"
	@$(COMPOSE) down
	@echo "$(GREEN)All services stopped.$(RESET)"

restart: down up ## Restart all services

logs: ## View logs from all services (follow mode)
	@$(COMPOSE) logs -f

logs-api: ## View API logs
	@$(COMPOSE) logs -f api

logs-workers: ## View worker logs
	@$(COMPOSE) logs -f worker-ingestion worker-eval

logs-web: ## View web frontend logs
	@$(COMPOSE) logs -f web

logs-temporal: ## View Temporal logs
	@$(COMPOSE) logs -f temporal temporal-ui

status: ## Show status of all containers
	@echo "$(CYAN)Container Status:$(RESET)"
	@$(COMPOSE) ps

health: ## Check health of all services
	@echo "$(CYAN)Checking service health...$(RESET)"
	@echo ""
	@$(ROOT_DIR)/scripts/health-check.sh

# ============================================================================
# DEV ASSISTANT MODE (lightweight MCP-powered stack)
# ============================================================================

dev-assist: _check-env ## Start dev assistant mode (minimal stack: API + Postgres + Qdrant + TEI)
	@echo "$(CYAN)Starting Dev Assistant Mode...$(RESET)"
	@$(COMPOSE_DEV) up -d
	@echo ""
	@echo "$(GREEN)$(BOLD)Dev Assistant Mode is ready!$(RESET)"
	@echo ""
	@echo "$(CYAN)Services:$(RESET)"
	@echo "  API:          http://localhost:8001"
	@echo "  API Docs:     http://localhost:8001/docs"
	@echo "  Qdrant:       http://localhost:6333/dashboard"
	@echo ""
	@echo "$(CYAN)MCP Endpoints:$(RESET)"
	@echo "  List tools:   GET  /mcp/tools"
	@echo "  Call tool:    POST /mcp/tools/{name}  (with X-Repo-ID header)"
	@echo ""
	@echo "$(CYAN)Quick Start:$(RESET)"
	@echo "  1. Add a repo:  curl -X POST localhost:8001/repos -H 'Content-Type: application/json' -d '{\"url\": \"https://github.com/owner/repo\"}'"
	@echo "  2. Wait for indexing (check status at GET /repos/{id})"
	@echo "  3. Use MCP tools with X-Repo-ID header"
	@echo ""
	@echo "$(CYAN)Commands:$(RESET)"
	@echo "  make dev-assist-logs   - View logs"
	@echo "  make dev-assist-down   - Stop services"
	@echo "  make dev-assist-status - Check container status"
	@echo ""

dev-assist-down: ## Stop dev assistant mode
	@echo "$(CYAN)Stopping Dev Assistant Mode...$(RESET)"
	@$(COMPOSE_DEV) down
	@echo "$(GREEN)Dev Assistant Mode stopped.$(RESET)"

dev-assist-logs: ## View dev assistant logs
	@$(COMPOSE_DEV) logs -f

dev-assist-status: ## Show status of dev assistant containers
	@echo "$(CYAN)Dev Assistant Container Status:$(RESET)"
	@$(COMPOSE_DEV) ps

dev-assist-rebuild: ## Rebuild dev assistant API image
	@echo "$(CYAN)Rebuilding Dev Assistant API...$(RESET)"
	@$(COMPOSE_DEV) build --no-cache api
	@echo "$(GREEN)Rebuild complete. Run 'make dev-assist' to start.$(RESET)"

# ============================================================================
# BUILD COMMANDS
# ============================================================================

build: ## Build all custom images
	@echo "$(CYAN)Building images...$(RESET)"
	@$(COMPOSE) build

rebuild: ## Rebuild all images from scratch (no cache)
	@echo "$(CYAN)Rebuilding images (no cache)...$(RESET)"
	@$(COMPOSE) build --no-cache

# ============================================================================
# SHELL ACCESS
# ============================================================================

shell-api: ## Open shell in API container
	@$(COMPOSE) exec api /bin/bash

shell-worker: ## Open shell in worker container
	@$(COMPOSE) exec worker-ingestion /bin/bash

shell-web: ## Open shell in web container
	@$(COMPOSE) exec web /bin/sh

db-shell: ## Open PostgreSQL shell
	@$(COMPOSE) exec postgres psql -U chronoforge -d chronoforge

db-lakefs: ## Open PostgreSQL shell for LakeFS database
	@$(COMPOSE) exec postgres psql -U chronoforge -d lakefs

# ============================================================================
# TESTING & LINTING
# ============================================================================

test: test-api test-workers test-cli ## Run all tests

test-api: ## Run API tests
	@echo "$(CYAN)Running API tests...$(RESET)"
	@$(COMPOSE) exec api pytest -v

test-workers: ## Run worker tests
	@echo "$(CYAN)Running worker tests...$(RESET)"
	@$(COMPOSE) exec worker-ingestion pytest -v

test-cli: ## Run CLI tests
	@echo "$(CYAN)Running CLI tests...$(RESET)"
	@$(ACTIVATE) && cd cli && pytest -v

lint: ## Run linters on all Python code
	@echo "$(CYAN)Running linters...$(RESET)"
	@$(ACTIVATE) && cd api && ruff check .
	@$(ACTIVATE) && cd workers && ruff check .
	@$(ACTIVATE) && cd cli && ruff check .

format: ## Format all Python code
	@echo "$(CYAN)Formatting code...$(RESET)"
	@$(ACTIVATE) && cd api && ruff format .
	@$(ACTIVATE) && cd workers && ruff format .
	@$(ACTIVATE) && cd cli && ruff format .

typecheck: ## Run type checking
	@echo "$(CYAN)Running type checks...$(RESET)"
	@$(ACTIVATE) && cd api && mypy app
	@$(ACTIVATE) && cd workers && mypy activities workflows

# ============================================================================
# LOCAL INSTALLATION (for IDE support)
# ============================================================================

install: venv install-api install-workers install-cli install-web ## Install all local dependencies
	@echo ""
	@echo "$(GREEN)$(BOLD)All dependencies installed!$(RESET)"
	@echo "Activate the virtual environment with: $(CYAN)source .venv/bin/activate$(RESET)"

venv: ## Create Python virtual environment
	@if [ ! -d "$(VENV_DIR)" ]; then \
		echo "$(CYAN)Creating virtual environment...$(RESET)"; \
		python3 -m venv $(VENV_DIR); \
		echo "$(GREEN)✓$(RESET) Virtual environment created at $(VENV_DIR)"; \
	else \
		echo "$(GREEN)✓$(RESET) Virtual environment already exists"; \
	fi

install-api: venv ## Install API dependencies locally
	@echo "$(CYAN)Installing API dependencies...$(RESET)"
	@$(ACTIVATE) && cd api && $(POETRY) install
	@echo "$(GREEN)✓$(RESET) API dependencies installed"

install-workers: venv ## Install worker dependencies locally
	@echo "$(CYAN)Installing worker dependencies...$(RESET)"
	@$(ACTIVATE) && cd workers && $(POETRY) install
	@echo "$(GREEN)✓$(RESET) Worker dependencies installed"

install-cli: venv ## Install CLI locally
	@echo "$(CYAN)Installing CLI...$(RESET)"
	@$(ACTIVATE) && cd cli && $(POETRY) install
	@echo "$(GREEN)✓$(RESET) CLI installed"

install-web: ## Install web dependencies locally
	@echo "$(CYAN)Installing web dependencies...$(RESET)"
	@cd web && npm install
	@echo "$(GREEN)✓$(RESET) Web dependencies installed"

install-dev: install ## Install all deps with dev extras
	@echo "$(CYAN)Installing dev dependencies...$(RESET)"
	@$(ACTIVATE) && cd api && $(POETRY) install --with dev
	@$(ACTIVATE) && cd workers && $(POETRY) install --with dev
	@$(ACTIVATE) && cd cli && $(POETRY) install --with dev
	@echo "$(GREEN)✓$(RESET) Dev dependencies installed"

# ============================================================================
# SETUP & CLEANUP
# ============================================================================

setup: ## First-time setup (run this first!)
	@$(ROOT_DIR)/scripts/dev-setup.sh

reset: down ## Reset all data (keeps images)
	@echo "$(YELLOW)Warning: This will delete all data volumes!$(RESET)"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ]
	@echo "$(CYAN)Removing volumes...$(RESET)"
	@$(COMPOSE) down -v
	@echo "$(GREEN)All data has been reset.$(RESET)"

nuke: ## Nuclear option - remove everything (containers, images, volumes)
	@echo "$(RED)Warning: This will delete ALL containers, images, and volumes!$(RESET)"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ]
	@echo "$(CYAN)Nuking everything...$(RESET)"
	@$(COMPOSE) down -v --rmi all
	@echo "$(GREEN)Everything has been removed.$(RESET)"

clean: ## Clean up temporary files and caches
	@echo "$(CYAN)Cleaning up...$(RESET)"
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "node_modules" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "dist" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@rm -rf docs/site 2>/dev/null || true
	@echo "$(GREEN)Cleanup complete.$(RESET)"

# ============================================================================
# CLI SHORTCUTS
# ============================================================================

cli: ## Run the ChronoForge CLI
	@$(ACTIVATE) && cd cli && python -m chronoforge_cli.main $(ARGS)

cli-status: ## Check API status via CLI
	@$(ACTIVATE) && cd cli && python -m chronoforge_cli.main status

cli-repos: ## List repos via CLI
	@$(ACTIVATE) && cd cli && python -m chronoforge_cli.main repos list

# ============================================================================
# DOCUMENTATION
# ============================================================================

docs: install-docs ## Serve documentation locally (hot reload)
	@echo "$(CYAN)Starting documentation server...$(RESET)"
	@echo "$(GREEN)Documentation available at: http://localhost:8000$(RESET)"
	@$(ACTIVATE) && cd docs && mkdocs serve -a localhost:8000

docs-build: install-docs ## Build documentation to docs/site/
	@echo "$(CYAN)Building documentation...$(RESET)"
	@$(ACTIVATE) && cd docs && mkdocs build
	@echo "$(GREEN)Documentation built to docs/site/$(RESET)"

docs-clean: ## Remove built documentation
	@echo "$(CYAN)Cleaning documentation...$(RESET)"
	@rm -rf docs/site
	@echo "$(GREEN)Documentation cleaned.$(RESET)"

install-docs: venv ## Install documentation dependencies
	@if ! $(PYTHON) -c "import mkdocs" 2>/dev/null; then \
		echo "$(CYAN)Installing documentation dependencies...$(RESET)"; \
		$(ACTIVATE) && pip install -e "api[docs]"; \
		echo "$(GREEN)✓$(RESET) Documentation dependencies installed"; \
	fi

# ============================================================================
# INTERNAL HELPERS
# ============================================================================

_check-env:
	@if [ ! -f .env ]; then \
		echo "$(RED)Error: .env file not found!$(RESET)"; \
		echo "Run '$(GREEN)make setup$(RESET)' first."; \
		exit 1; \
	fi

_wait-healthy:
	@echo "$(CYAN)Waiting for services to be healthy...$(RESET)"
	@sleep 5
	@$(ROOT_DIR)/scripts/health-check.sh --wait
