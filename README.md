# musiva

> *opus musivum*: the art of mosaic.

**musiva** is a Python package and CLI for the whole lifecycle of raster mosaics on OGC servers:

```
sources ─▶ preprocess ─▶ mosaic ─▶ publish ─▶ cache (GWC)      download ◀─ WFS / HTTP
               │                      ▲                            ▲
               └──────▶ tile index ───┴──── published as WFS ──────┘
```

- **Preprocess** GeoTIFFs for the web: tiling, compression, overviews, optional Cloud Optimized GeoTIFF (COG).
- **Compose** mosaics through a VRT and stream them to GeoTIFF/COG, without loading the mosaic in memory.
- **Build a tile index** (GeoPackage) with footprints, download URLs and checksums, aligned with STAC.
- **Publish** the mosaic and the index to **GeoServer**, and manage the **GeoWebCache** cache (enable, seed, truncate).
- **Download** tiles from a WFS tile index or a plain web server: in parallel, resumable, verified.
- **Basic authentication** for both the GeoServer REST API and protected downloads.

> **Status: pre-alpha.**
> The first release, `0.1.0a1`, targets GeoTIFF/COG and GeoServer.
> See the [design document](docs/DESIGN.md) for scope and roadmap; STAC support is planned for T1.

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) for development

GDAL is **not** required on the system: the `rasterio` and `pyogrio` wheels bundle it.

## Installation

```bash
pip install --pre musiva        # once 0.1.0a1 is published
```

From source:

```bash
git clone https://github.com/pasing/musiva.git
cd musiva
uv sync
uv run musiva info              # check versions and the GDAL drivers musiva needs
```

## Usage

```bash
musiva --help
musiva --version
musiva info [--json]
```

The commands `inspect`, `preprocess`, `mosaic`, `index`, `publish`, `cache`, `download` and `run`
arrive in the next phases (see the design document).

## Configuration

Settings come, in order of precedence, from CLI flags, `MUSIVA_*` environment variables, a `.env` file
and a `musiva.toml` project file. See [`.env.example`](.env.example). Credentials are never accepted as
command-line arguments.

## Development

```bash
uv sync                                  # install with dev tools
uv run pre-commit install                # ruff + mypy on every commit
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest -m "not integration"       # unit tests, no network
uv run pytest -m integration             # needs a GeoServer, see tests/integration/README.md
```

Contributor and AI-agent conventions live in [AGENTS.md](AGENTS.md).

## License

[MIT](LICENSE.md)
