# Show the available commands
default:
    @just --list

# Install the theme and everything needed to work on it
install:
    uv sync
    uv run playwright install --only-shell chromium

# Build the docs
docs:
    uv run python -m sphinx --fail-on-warning --keep-going docs docs/_build/html

# Serve the docs at http://localhost:8000, and rebuild on changes
serve:
    uv run sphinx-autobuild --watch src -a docs docs/_build/html

# Run the tests, optionally with arguments for pytest
test *args:
    uv run pytest -n auto {{ args }}

# Check the code style
lint:
    uv run ruff check .
    uv run ruff format --check .

# Fix the code style
format:
    uv run ruff check --fix .
    uv run ruff format .

# Build the package
build:
    uv build --clear
    uvx twine check --strict dist/*
