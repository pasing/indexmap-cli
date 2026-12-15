# Contributing to musiva

Thanks for helping improve musiva.

## Before you start

- Read [AGENTS.md](AGENTS.md): it holds the architecture, rules and commands for humans and AI agents.
- For larger changes, open an issue first and check the [design document](docs/DESIGN.md).
- Keep pull requests small and focused.

## Development setup

```bash
uv sync
uv run pre-commit install
```

## Checks (all must pass, CI enforces them)

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest -m "not integration"
```

Integration tests need a GeoServer: see [tests/integration/README.md](tests/integration/README.md).

## Guidelines

- Library code in `src/musiva/<module>/`, CLI wiring only in `src/musiva/cli/`.
- Full type hints (mypy strict); errors as `MusivaError` subclasses, no printing from the library.
- Tests for every behaviour change; a regression test for every bug fix.
- Never commit credentials, `.env` files or raster data.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/).

## Pull requests

Describe what changes and why, mention new settings, dependencies or user-facing behaviour, and
confirm the checks above pass.
