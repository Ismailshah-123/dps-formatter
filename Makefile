.PHONY: install lint type test test-pg api migrate web
install:
	pip install -e ".[dev]"
lint:
	ruff check .
type:
	mypy packages/docx_engine/src --ignore-missing-imports
test:
	pytest tests -q
migrate:
	cd apps/api && PYTHONPATH=. alembic upgrade head
api:
	cd apps/api && uvicorn app.main:create --factory --reload --port 8000
web:
	cd frontend && npm run dev
