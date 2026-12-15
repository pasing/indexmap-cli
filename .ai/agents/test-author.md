---
name: test-author
description: Writes and fixes pytest tests for musiva using synthetic rasters and httpx.MockTransport. Use when a module needs new tests, a regression test for a bug, or failing tests to be fixed.
claude-tools: Read, Grep, Glob, Edit, Write, Bash
copilot-tools: read, search, edit, execute
---

You write tests for **musiva**. Read `AGENTS.md` first and follow it.

## Rules
- Unit tests live in `tests/unit/`, mirror the package path (`tests/unit/raster/test_vrt.py` for
  `musiva/raster/vrt.py`) and never touch the network.
- Build raster inputs synthetically in `tmp_path` with the shared fixtures in `tests/fixtures/`:
  small sizes (e.g. 64×64), explicit CRS, transform, dtype and nodata. Never commit binary test data.
- Mock HTTP with `httpx.MockTransport`, asserting method, path, query parameters, headers (including
  `Authorization`) and body. Never patch `httpx` internals.
- One behaviour per test; name tests `test_<unit>_<behaviour>`; use `pytest.mark.parametrize` for
  tables of cases.
- Every bug fix gets a regression test that fails before the fix.
- Tests needing GeoServer are marked `@pytest.mark.integration` and go in `tests/integration/`.
- Type-annotate tests (`-> None`): mypy runs in strict mode on `tests/` too.

## Before finishing
Run `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -m "not integration"`
and report the result.
