# AGENTS.md: musiva

Single source of instructions for AI coding agents (Claude Code, GitHub Copilot, Codex, Cursor…)
and a quick reference for human contributors. `CLAUDE.md` and `.github/copilot-instructions.md`
only point here.

## What musiva is

A Python package + CLI for the lifecycle of raster mosaics on OGC servers: web-oriented preprocessing
of GeoTIFFs, mosaic composition (GeoTIFF/COG), a STAC-aligned tile index (GeoPackage), publishing
mosaic and index to GeoServer, GeoWebCache seeding, and tile download from WFS or HTTP.
Scope, architecture and roadmap: [`docs/DESIGN.md`](docs/DESIGN.md).
**Read the relevant section of the design document before implementing a module.**

## Commands

```bash
uv sync                                   # install (runtime + dev)
uv run ruff check . && uv run ruff format --check .
uv run mypy                               # strict, on src/, tests/ and scripts/
uv run pytest -m "not integration"        # unit tests, no network
uv run pytest -m integration              # live GeoServer, see tests/integration/README.md
uv run python scripts/sync_agents.py      # regenerate sub-agent files after editing .ai/agents/
```

All four checks (ruff, format, mypy, unit tests) must pass before a commit; CI enforces them.

## Layout

```
src/musiva/
  config/    settings (pydantic-settings, MUSIVA_* env, .env, musiva.toml)
  core/      models, errors, manifest, files, parallel, logging, environment
  raster/    inspect, profiles, preprocess, vrt, mosaic, cog
  index/     schema (STAC-aligned), build, io (pyogrio, GeoPackage)
  stac/      mapping index records ⇄ STAC (T0: mapping only)
  http/      httpx client factory, auth
  ogc/       protocols, wfs, wcs; geoserver/ (rest, workspace, coverage, feature, style, gwc)
  transfer/  index sources and download engine
  pipeline/  musiva.toml runner
  cli/       Typer commands: thin, no business logic
tests/unit/         mirrors src/musiva/, no network
tests/integration/  live GeoServer (@pytest.mark.integration)
```

## Rules

### Architecture
- Library first: logic lives in importable, typed modules; `cli/` only parses options, calls the
  library and formats output. Library code never prints; it returns results or raises `MusivaError`
  subclasses (`musiva.core.errors`).
- Server-specific code goes behind the protocols in `ogc/protocols.py` (`MapPublisher`,
  `CatalogPublisher`, `CacheManager`, `IndexSource`). GeoServer is one adapter, not the model.
- Heavy imports (`rasterio`, `pyogrio`, `pyproj`, `shapely`) happen inside functions used by a command,
  never at module level in `cli/` or `__init__.py`: `musiva --help` must stay fast.
- Every pipeline step is idempotent and records inputs/parameters in the run manifest.

### Raster / GDAL
- Never load a whole mosaic in memory. Mosaics go through a VRT and are written block by block;
  COG output uses the GDAL `COG` driver (no manual overview + copy).
- Read metadata without reading pixels whenever possible.
- Check that a tile set is coherent (CRS, resolution, bands, dtype, alignment) before mosaicking.
- Write outputs to `*.tmp` and rename atomically when complete.

### HTTP / OGC
- One shared `httpx.Client` per run (from `musiva.http`), always with explicit timeouts.
- TLS verification is **on** by default. Credentials come from settings/env/.netrc/stdin, are typed
  `SecretStr` and never appear in CLI arguments, logs, exceptions or `--json` output.
- WFS reads are paged (`count`/`startIndex`). GeoServer REST calls are idempotent (check, then create or
  update) and errors include status, URL and response body.

### Tile index and STAC
- Index fields map 1:1 to STAC Item fields (design document §4.4). Changing the schema means updating
  `stac/mapping.py` and keeping the STAC contract test green.

### Code style
- Python ≥ 3.11, full type hints, mypy strict; ruff rules in `pyproject.toml`.
- Absolute imports only (`from musiva.core.errors import …`).
- Google-style docstrings on public functions; comments explain *why*, not *what*.
- **Language**: everything in the repository is in English (code, comments, docstrings, CLI messages,
  docs, commit messages, PR and issue text). Talk to the maintainer in **Italian** in chat.
- Terminology: **tile** (map sheet), **tile index**, **mosaic**, **footprint**, **granule**
  (ImageMosaic only).

### Tests
- Synthetic rasters built in `tmp_path`; HTTP mocked with `httpx.MockTransport`; no binary fixtures.
- Each bug fix comes with a regression test. Each module ships with its tests.

### Git
- Conventional Commits (`feat(raster): …`, `fix(geoserver): …`, `docs: …`, `ci: …`).
- Small, focused commits; never commit `.env`, credentials or data.

## Sub-agents

Defined once in `.ai/agents/` and generated for Claude Code (`.claude/agents/`) and Copilot
(`.github/agents/`) by `scripts/sync_agents.py`; CI fails if they drift.

| Agent | Use it for |
|---|---|
| `geo-reviewer` | read-only review of GIS/OGC changes (CRS, GDAL options, memory, REST, credentials, STAC alignment) |
| `test-author` | writing or fixing tests with synthetic rasters and `MockTransport` |

When independent modules are developed in parallel, give each agent its own git worktree and
non-overlapping directories; integrate in the main session.
