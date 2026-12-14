install:
	python -m pip install -e '.[dev]'

test:
	pytest

lint:
	ruff check backend

run:
	uvicorn backend.app.main:app --reload
