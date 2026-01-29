.PHONY: help build-base build up down restart logs shell clean test

# Default target
.DEFAULT_GOAL := help

# Variables
DOCKER_COMPOSE = docker-compose
BASE_IMAGE = deepbriefparser-base:latest
APP_IMAGE = deepbriefparser:latest
CONTAINER_NAME = deepbriefparser

# Colors for output
BLUE = \033[0;34m
GREEN = \033[0;32m
YELLOW = \033[0;33m
RED = \033[0;31m
NC = \033[0m # No Color

##@ Help

help: ## Display this help message
	@echo "$(BLUE)DeepBriefParser - Makefile Commands$(NC)"
	@echo ""
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make $(GREEN)<target>$(NC)\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  $(GREEN)%-15s$(NC) %s\n", $$1, $$2 } /^##@/ { printf "\n$(BLUE)%s$(NC)\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

##@ Docker Build

build-base: ## Build base image with all dependencies (run when dependencies change)
	@echo "$(BLUE)Building base image with dependencies...$(NC)"
	docker build -f Dockerfile.baseimage -t $(BASE_IMAGE) .
	@echo "$(GREEN)✓ Base image built successfully$(NC)"

build: ## Build application image (fast, run when code changes)
	@echo "$(BLUE)Building application image...$(NC)"
	docker build --build-arg BASE_IMAGE=$(BASE_IMAGE) -t $(APP_IMAGE) .
	@echo "$(GREEN)✓ Application image built successfully$(NC)"

build-all: build-base build ## Build both base and application images

build-no-cache: ## Build application image without cache
	@echo "$(BLUE)Building application image (no cache)...$(NC)"
	docker build --no-cache --build-arg BASE_IMAGE=$(BASE_IMAGE) -t $(APP_IMAGE) .
	@echo "$(GREEN)✓ Application image built successfully$(NC)"

##@ Docker Compose

up: ## Start services with docker-compose
	@echo "$(BLUE)Starting services...$(NC)"
	$(DOCKER_COMPOSE) up -d
	@echo "$(GREEN)✓ Services started$(NC)"
	@echo "$(YELLOW)Access API at: http://localhost:8111$(NC)"
	@echo "$(YELLOW)View logs with: make logs$(NC)"

down: ## Stop services
	@echo "$(BLUE)Stopping services...$(NC)"
	$(DOCKER_COMPOSE) down
	@echo "$(GREEN)✓ Services stopped$(NC)"

restart: down up ## Restart services

up-build: build ## Build and start services
	@echo "$(BLUE)Building and starting services...$(NC)"
	$(DOCKER_COMPOSE) up -d --build
	@echo "$(GREEN)✓ Services started$(NC)"

##@ Logs & Monitoring

logs: ## View container logs (follow mode)
	$(DOCKER_COMPOSE) logs -f parser

logs-tail: ## View last 100 lines of logs
	$(DOCKER_COMPOSE) logs --tail=100 parser

status: ## Show container status
	@echo "$(BLUE)Container status:$(NC)"
	@docker ps -a --filter name=$(CONTAINER_NAME) --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

health: ## Check API health
	@echo "$(BLUE)Checking API health...$(NC)"
	@curl -s http://localhost:8111/health | python3 -m json.tool || echo "$(RED)API not responding$(NC)"

##@ Development

shell: ## Open shell in running container
	@docker exec -it $(CONTAINER_NAME) /bin/bash

shell-root: ## Open shell as root in running container
	@docker exec -it -u root $(CONTAINER_NAME) /bin/bash

run-local: ## Run parser locally (not in Docker)
	@echo "$(BLUE)Running parser locally...$(NC)"
	uv run python parser.py

test-local: ## Run tests locally
	@echo "$(BLUE)Running tests...$(NC)"
	uv run python -m pytest -v

##@ Cleaning

clean: ## Remove containers and images
	@echo "$(BLUE)Cleaning up...$(NC)"
	$(DOCKER_COMPOSE) down -v
	@docker rmi $(APP_IMAGE) 2>/dev/null || true
	@echo "$(GREEN)✓ Cleaned up$(NC)"

clean-all: clean ## Remove all images including base
	@echo "$(BLUE)Removing all images...$(NC)"
	@docker rmi $(BASE_IMAGE) 2>/dev/null || true
	@echo "$(GREEN)✓ All images removed$(NC)"

prune: ## Remove unused Docker resources
	@echo "$(YELLOW)Warning: This will remove unused Docker resources$(NC)"
	@read -p "Continue? [y/N] " -n 1 -r; \
	echo; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		docker system prune -f; \
		echo "$(GREEN)✓ Docker resources pruned$(NC)"; \
	fi

##@ Quick Commands

dev: build up logs ## Build, start and show logs (development workflow)

rebuild: clean build-all up ## Full rebuild and restart

quick: build restart logs ## Quick rebuild and restart (code changes only)

##@ Database & Tokens

# Prefer docker-compose path if present
DB_FILE ?= $(if $(wildcard data/db.json),data/db.json,db.json)

view-tokens: ## View current tokens from db.json
	@echo "$(BLUE)Current tokens:$(NC)"
	@cat $(DB_FILE) | python3 -m json.tool 2>/dev/null || echo "$(YELLOW)No tokens found$(NC)"

backup-db: ## Backup db.json
	@echo "$(BLUE)Backing up database...$(NC)"
	@cp $(DB_FILE) $(DB_FILE).backup.$(shell date +%Y%m%d_%H%M%S)
	@echo "$(GREEN)✓ Database backed up$(NC)"

##@ API Testing

test-health: ## Test health endpoint
	@curl -s http://localhost:8111/health | python3 -m json.tool

test-auth: ## Test auth endpoint
	@curl -s http://localhost:8111/auth | python3 -m json.tool

test-refresh: ## Trigger manual token refresh
	@echo "$(BLUE)Triggering manual refresh...$(NC)"
	@curl -s -X POST http://localhost:8111/refresh | python3 -m json.tool

##@ Info

info: ## Show project information
	@echo "$(BLUE)DeepBriefParser Information$(NC)"
	@echo ""
	@echo "Base Image:        $(BASE_IMAGE)"
	@echo "App Image:         $(APP_IMAGE)"
	@echo "Container:         $(CONTAINER_NAME)"
	@echo "API Port:          8111"
	@echo ""
	@echo "$(BLUE)Useful commands:$(NC)"
	@echo "  make dev         - Start development (build, up, logs)"
	@echo "  make quick       - Quick restart after code changes"
	@echo "  make build-base  - Rebuild when dependencies change"
	@echo "  make logs        - View container logs"
	@echo "  make health      - Check API health"
