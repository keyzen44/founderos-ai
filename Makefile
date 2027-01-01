# FounderOS AI — common local commands

.PHONY: help setup backend frontend test lint migrate upgrade backup docker-up docker-down clean

help:
	@echo "FounderOS AI commands:"
	@echo "  make setup       Create env and Python venv, install backend deps"
	@echo "  make backend     Run the FastAPI dev server"
	@echo "  make frontend    Run the Vite dev server"
	@echo "  make test        Run backend tests"
	@echo "  make lint        Type-check the frontend"
	@echo "  make backup      Copy the SQLite database to backups/ (verified)"
	@echo "  make migrate     Create a new Alembic migration (usage: make migrate m='message')"
	@echo "  make upgrade     Apply all migrations"
	@echo "  make docker-up   Start backend + frontend with Docker Compose"
	@echo "  make docker-down Stop Compose services"
	@echo "  make clean       Remove caches and build output"

setup:
	@test -f .env || cp .env.example .env
	cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

backend:
	cd backend && . .venv/bin/activate && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm install && npm run dev

test:
	cd backend && . .venv/bin/activate && pytest -q

lint:
	cd frontend && npm run lint

backup:
	python3 scripts/backup_db.py

migrate:
	cd backend && . .venv/bin/activate && alembic revision --autogenerate -m "$(m)"

upgrade:
	cd backend && . .venv/bin/activate && alembic upgrade head

docker-up:
	docker compose up --build

docker-down:
	docker compose down

clean:
	rm -rf frontend/dist frontend/node_modules backend/.venv backend/data backend/**/__pycache__ backend/.pytest_cache
