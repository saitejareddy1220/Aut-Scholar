.PHONY: up down logs test fmt clean help doctor

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

doctor: ## Run environment diagnostic checks
	@echo "Running environment doctor..."
	@bash scripts/doctor.sh

up: ## Start all services with docker-compose
	docker-compose up -d

down: ## Stop all services
	docker-compose down

logs: ## Tail logs from all services
	docker-compose logs -f

logs-api: ## Tail logs from API service only
	docker-compose logs -f api

logs-worker: ## Tail logs from worker service only
	docker-compose logs -f worker

logs-ui: ## Tail logs from UI service only
	docker-compose logs -f ui

build: ## Build all Docker images
	docker-compose build

rebuild: ## Rebuild all images and restart services
	docker-compose down
	docker-compose build --no-cache
	docker-compose up -d

test: ## Run tests in Docker (auto-setup from clean state)
	@echo "🧪 Running tests from clean state..."
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "Step 1: Checking Docker daemon..."
	@if ! docker ps >/dev/null 2>&1; then \
		echo "❌ ERROR: Docker is not running!"; \
		echo ""; \
		echo "Please start Docker:"; \
		echo "  macOS: open -a Docker"; \
		echo "  Linux: sudo systemctl start docker"; \
		echo ""; \
		exit 1; \
	fi
	@echo "✓ Docker is running"
	@echo ""
	@echo "Step 2: Starting database and Redis..."
	@docker-compose up -d db redis
	@echo "✓ Services started"
	@echo ""
	@echo "Step 3: Waiting for services to be ready..."
	@sleep 5
	@echo "✓ Services ready"
	@echo ""
	@echo "Step 4: Running database migrations..."
	@docker-compose run --rm api alembic upgrade head
	@echo "✓ Migrations complete"
	@echo ""
	@echo "Step 5: Running tests..."
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@docker-compose run --rm api pytest -q
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo "✅ Tests completed"

test-unit: ## Run unit tests only (no Docker required)
	@echo "Running unit tests..."
	pytest tests/ -v -m "not integration"

test-integration: ## Run integration tests (requires Docker)
	@echo "Running integration tests..."
	@echo "Ensuring Docker services are running..."
	@docker-compose up -d db redis
	@echo "Waiting for services to be ready..."
	@sleep 5
	@echo "Running migrations..."
	@docker-compose run --rm api alembic upgrade head || true
	@echo "Executing integration tests..."
	@docker-compose run --rm api pytest tests/ -v -m integration

test-all: ## Run all tests in Docker
	docker-compose exec api pytest /app/tests -v
	@echo "Tests completed"

test-local: ## Run tests locally (requires local Python environment)
	pytest tests/ -v

fmt: ## Format code with black and isort
	@echo "Formatting code..."
	black apps/ packages/ tests/ --line-length 100
	isort apps/ packages/ tests/ --profile black
	@echo "Formatting completed"

lint: ## Lint code with flake8
	@echo "Linting code..."
	flake8 apps/ packages/ tests/ --max-line-length 100 --extend-ignore E203,W503
	@echo "Linting completed"

check: fmt lint test ## Run format, lint, and test

clean: ## Clean up containers, volumes, and cache
	docker-compose down -v
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true

ps: ## Show running containers
	docker-compose ps

shell-api: ## Open shell in API container
	docker-compose exec api /bin/sh

shell-worker: ## Open shell in worker container
	docker-compose exec worker /bin/sh

shell-db: ## Open PostgreSQL shell
	docker-compose exec db psql -U autscholar -d autscholar

reset-db: ## Reset database (WARNING: deletes all data)
	docker-compose down -v
	docker-compose up -d db redis
	@echo "Database reset completed"

dev: ## Start services in development mode
	docker-compose up

prod: ## Start services in production mode
	ENVIRONMENT=production docker-compose up -d

health: ## Check health of all services
	@echo "Checking API health..."
	@curl -f http://localhost:$${API_PORT:-8000}/health || echo "API is not healthy"
	@echo "\nChecking UI accessibility..."
	@curl -f http://localhost:$${UI_PORT:-8501}/ || echo "UI is not accessible"
	@echo "\nChecking database..."
	@docker-compose exec db pg_isready -U autscholar || echo "Database is not ready"
	@echo "\nChecking Redis..."
	@docker-compose exec redis redis-cli ping || echo "Redis is not ready"

migrate: ## Run database migrations
	@echo "Running database migrations..."
	alembic upgrade head
	@echo "Migrations completed"

migrate-down: ## Rollback last migration
	@echo "Rolling back last migration..."
	alembic downgrade -1

migrate-history: ## Show migration history
	alembic history

migrate-create: ## Create a new migration (use MSG="description")
	alembic revision --autogenerate -m "$(MSG)"

seed: ## Seed database with sample data
	@echo "Seeding database..."
	python scripts/seed_db.py
	@echo "Database seeded"

db-shell: ## Open PostgreSQL shell
	docker-compose exec db psql -U autscholar -d autscholar
