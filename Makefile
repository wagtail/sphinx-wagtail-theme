.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "%-12s %s\n", $$1, $$2}'

.PHONY: install
install: ## Install the theme and everything needed to work on it
	python -m pip install --upgrade pip
	python -m pip install --editable . --group dev
	python -m playwright install --only-shell chromium

.PHONY: docs
docs: ## Build the docs
	python -m sphinx --fail-on-warning --keep-going docs docs/_build/html

.PHONY: serve
serve: ## Serve the docs at http://localhost:8000, and rebuild on changes
	python -m sphinx_autobuild --watch src -a docs docs/_build/html

.PHONY: test
test: ## Run all tests
	python -m pytest -n auto

.PHONY: lint
lint: ## Check the code style
	ruff check .
	ruff format --check .

.PHONY: format
format: ## Fix the code style
	ruff check --fix .
	ruff format .

.PHONY: build
build: ## Build the package
	rm -rf dist
	python -m build
	twine check --strict dist/*
