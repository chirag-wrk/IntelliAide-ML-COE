.PHONY: build test lint clean install

install:
	pip install -e ".[all]"

lint:
	ruff check src/intelliaide/
	ruff format --check src/intelliaide/

test:
	pytest tests/ -v --tb=short

build:
	python -m build

clean:
	rm -rf dist/ build/ *.egg-info src/*.egg-info
