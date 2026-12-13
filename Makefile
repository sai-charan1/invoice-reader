.PHONY: install lint type test cov e2e run samples docker check clean

install:
	pip install -e ".[dev,e2e]"

lint:
	ruff check .
	ruff format --check .

type:
	mypy src

test:
	pytest --ignore=tests/e2e

cov:
	pytest --ignore=tests/e2e --cov=freight_invoice_reader --cov-report=term-missing

e2e:
	playwright install chromium
	pytest -m e2e

run:
	python -m freight_invoice_reader serve --port 8000

samples:
	python tests/support/make_samples.py

docker:
	docker build -t freight-invoice-reader .

check: lint type cov

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage dist
