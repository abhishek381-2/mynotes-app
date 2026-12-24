# Small helper so you do not need to memorise long commands.
# Usage: make <target>
.PHONY: help up down logs test build size kind-up kind-load kind-down deploy clean

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

## ---------- local docker ----------
up: ## start the 3 tiers with docker compose
	docker compose up --build -d
	@echo "frontend -> http://localhost:8080   api -> http://localhost:8000/docs"

down: ## stop everything
	docker compose down

logs: ## follow logs
	docker compose logs -f

## ---------- images ----------
build: ## build both images
	docker build -t notes-api:v1 ./app
	docker build -t notes-web:v1 ./frontend

size: ## show image sizes (record this number!)
	docker images | grep -E 'notes-|REPOSITORY'
	@docker history notes-api:v1 | head -20

## ---------- tests ----------
test: ## run unit tests without a database
	cd app && SKIP_DB=1 python -m pytest -q

## ---------- kubernetes (kind) ----------
kind-up: ## create the local cluster
	kind create cluster --config kind/kind-config.yaml

kind-load: ## build both images and load them into kind
	docker build -t notes-api:v1 ./app
	docker build -t notes-web:v1 ./frontend
	kind load docker-image notes-api:v1 notes-web:v1 --name notes

kind-down: ## delete the local cluster
	kind delete cluster --name notes

deploy: kind-load ## build, load, and apply manifests to the current cluster
	kubectl apply -f k8s/

clean: ## remove everything local
	docker compose down -v