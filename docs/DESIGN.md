# musiva: design document

> Status: approved · phase 0 done · Updated: 2026-12-15 · T0 target: `0.1.0a1` (alpha) release

---

## 0. Overview

musiva is a **Python package for the lifecycle of raster mosaics on OGC servers**:

```
 GeoTIFF sources
       │
       ▼
 ┌─────────────┐   ┌───────────┐   ┌───────────┐   ┌───────────────┐   ┌──────────┐
 │ preprocess  │──▶│  mosaic   │──▶│  publish  │──▶│ cache (GWC)   │   │ download │
 │ (web-ready) │   │ VRT→TIFF/ │   │ GeoServer │   │ seed/truncate │   │ WFS/HTTP │
 └─────────────┘   │  COG      │   └───────────┘   └───────────────┘   └──────────┘
       │           └───────────┘         ▲                                   ▲
       │                                 │                                   │
       └──────────▶ index (GPKG) ────────┴────── published as WFS layer ─────┘
```

The loop is closed: the **tile index** built by musiva (footprint and URL of every tile) is published to
GeoServer as a WFS layer, and it is exactly the index that the `download` command consumes.

**T0 (alpha)**: GeoTIFF in and out, COG as an option, GeoServer as the only server, Basic authentication.

---

## 1. Name

### **`musiva`**

- From *opus musivum* / *arte musiva*, the Latin and Italian term for the art of mosaic. Short,
  pronounceable, distinctive.
- **Available on PyPI** (checked on 2026-12-15) and not clashing with well-known libraries.
- CLI command: `musiva` (same name for distribution, import and command).
- Environment variables: `MUSIVA_` prefix.

| Alternatives considered | PyPI | Notes |
|---|---|---|
| `tesselo` | available | from *tessella* (a mosaic tile); less distinctive |
| `ogcmosaic` | available | descriptive but tied to "OGC" and hard to remember |
| `mosaicflow` | available | generic |
| ~~`tessera`, `tesserae`, `geomosaic`, `mosaico`~~ | taken | — |

Glossary for code and docs: **tile** (map sheet), **tile index**, **mosaic**, **footprint**,
**granule** (ImageMosaic vocabulary only).

---

## 2. Scope by milestone

### T0: `0.1.0a1` (alpha)

| Feature | In T0 alpha | Notes |
|---|---|---|
| Source inspection (`inspect`) | ✅ | metadata, CRS, resolution, nodata, tile-set coherence |
| Web-oriented preprocessing | ✅ | tiled GeoTIFF + compression + overviews; optional COG |
| Mosaic composition | ✅ | VRT → GeoTIFF or COG, block by block (never the whole mosaic in RAM) |
| Tile index | ✅ | GeoPackage with footprints and attributes |
| Publish mosaic to GeoServer | ✅ | (a) single GeoTIFF/COG file, (b) ImageMosaic over a granule directory |
| Publish index to GeoServer | ✅ | GeoPackage datastore → WFS layer |
| GeoWebCache | ✅ | layer enablement, seed/reseed/truncate, task status |
| Tile download from WFS (index) | ✅ | paged, bbox/AOI/ID filters, parallel, resumable |
| Tile download from an HTTP web server | ✅ | URL field of the index or URL template |
| Basic authentication | ✅ | separate credentials for GeoServer REST and for downloads |
| Declarative pipeline (`musiva.toml` + `run`) | ✅ | same code as the single commands |

### T0: `0.1.0b1` (beta) and `0.1.0` (stable)
- Download via **WCS 2.0 GetCoverage**, subsetting on each tile footprint.
- ImageMosaic ZIP upload (alpha: shared external directory only), incremental harvesting of new granules.
- Custom GWC gridsets (e.g. EPSG:6875 / 3003 / 32632-33), seeding limited to a bbox.
- COG validation report, default SLD styles (RGB orthophoto, DTM with hillshade/colour map).
- Integration tests against GeoServer in Docker in CI.

### T1 (outside T0, listed to shape the architecture)
- Other servers: MapServer, QGIS Server, **OGC API** servers (Features/Coverages/Tiles).
- Index on PostGIS, time dimension (ImageMosaic with `TimeAttribute`).
- **STAC** as a first-class standard (see §4.10): static catalog export, publishing to a STAC API, download
  from a STAC API, index as stac-geoparquet. **T0 lays the groundwork**: index schema, models and interfaces
  are already STAC-aligned, so nothing has to be rewritten in T1.
- Token/OAuth2/API-key auth, keyring.
- Vector data (SHP/DXF merge → GeoPackage).

---

## 3. Architecture

### 3.1 Principles

1. **Library first, CLI second.** All logic lives in importable, typed modules. The CLI is a thin Typer
   layer with no logic.
2. **Ports and adapters for servers.** `MapPublisher`, `CatalogPublisher`, `CacheManager` and `IndexSource`
   are `Protocol`s. GeoServer is the first implementation, so T1 adds servers without touching the rest.
3. **Streaming, never everything in memory.** Mosaics go through a VRT and GDAL reads and writes block by
   block. WFS pages are read one at a time. Downloads stream straight to disk.
4. **Idempotence.** Every step writes a *manifest* (JSON) with inputs, parameters and hashes. Re-running
   skips what is up to date (`--force` to redo).
5. **One configuration model.** Precedence: CLI flags → `MUSIVA_*` environment variables → `.env` →
   `musiva.toml` → defaults. Everything validated with `pydantic-settings`.
6. **Secure by default.** TLS verified, a timeout on every request, credentials never printed and never
   accepted as plain CLI arguments.
7. **Fast CLI start-up.** Heavy imports (`rasterio`, `pyogrio`) are loaded only by the command using them.

### 3.2 Package layout

```text
src/musiva/
  __init__.py              # __version__, minimal public API
  py.typed
  config/
    settings.py            # pydantic-settings: ServerSettings, AuthSettings, RuntimeSettings
    project.py             # musiva.toml model (declarative pipeline)
  core/
    models.py              # TileInfo, RasterSpec, MosaicResult, IndexRecord… (dataclass/pydantic)
    errors.py              # MusivaError → ConfigError, RasterError, OGCError, TransferError
    manifest.py            # idempotent step state (hash of inputs + parameters)
    files.py               # file discovery, extensions, sidecar files
    parallel.py            # process/thread executors with limits and progress
    log.py                 # structured logging + rich output
    environment.py         # versions and GDAL driver check (musiva info)
  raster/
    inspect.py             # metadata without reading pixels; tile-set coherence check
    profiles.py            # preprocessing profiles: rgb-ortho, dem, generic (+ custom from toml)
    preprocess.py          # warp/retile/compress/overviews per file (in worker processes)
    vrt.py                 # in-house VRT XML builder (no osgeo.gdal dependency)
    mosaic.py              # VRT → GeoTIFF/COG via GDAL drivers; "granule set" mode for ImageMosaic
    cog.py                 # COG validation (IFD layout, overviews, tiling)
  index/
    schema.py              # index schema (fields, types, version)
    build.py               # footprints + attributes from TileInfo; URLs from a template
    io.py                  # GPKG read/write via pyogrio (no pandas)
  http/
    client.py              # httpx.Client factory: auth, timeouts, retry/backoff, pool, User-Agent
    auth.py                # BasicAuth from settings / .netrc / stdin
  stac/                    # T0: mapping + contract test only; T1: export, API, download
    mapping.py             # IndexRecord/TileInfo ⇄ STAC Item/Collection (plain dicts, no dependencies)
    media.py               # asset media types (GeoTIFF, COG, GPKG…) and roles
  ogc/
    protocols.py           # MapPublisher, CatalogPublisher, CacheManager, IndexSource (typing.Protocol)
    wfs.py                 # paged WFS 2.0 client (count/startIndex), bbox/CQL filters
    wcs.py                 # (beta) GetCoverage per footprint
    geoserver/
      rest.py              # low-level REST client (errors → OGCError with the response body)
      workspace.py         # ensure workspace / namespace
      coverage.py          # GeoTIFF store (upload/external), ImageMosaic (external + harvest)
      feature.py           # GeoPackage datastore + featuretype (index → WFS)
      style.py             # SLD upload and layer association
      gwc.py               # GWC layer, gridsets, seed/reseed/truncate, task status
      publisher.py         # MapPublisher/CacheManager implementation for GeoServer
  transfer/
    sources.py             # WfsIndexSource, HttpTemplateSource, (beta) WcsSource
    download.py            # parallel download, .part + rename, Range resume, checksums
  pipeline/
    runner.py              # runs musiva.toml steps with the same functions as the CLI
  cli/
    app.py                 # Typer root, global options (--config, --verbose, --json)
    _common.py             # shared options, error handling → exit codes
    inspect.py  preprocess.py  mosaic.py  index.py
    publish.py  cache.py  download.py  run.py  server.py
tests/
  unit/                    # no network, synthetic rasters, httpx MockTransport
  integration/             # GeoServer in Docker (`integration` marker)
  fixtures/                # synthetic raster generators
docs/
  DESIGN.md  architecture.md  geoserver.md  cli.md
examples/
  musiva.toml              # example pipeline
```

### 3.3 Dependencies

| Role | T0 | Why |
|---|---|---|
| Raster | `rasterio>=1.4` | wheels bundle GDAL (3.12 at the time of writing) with the **COG** and **VRT** drivers: no system GDAL |
| Vector (index) | `pyogrio`, `shapely>=2`, `pyproj` | GPKG writing with `pyogrio.raw.write`, no pandas |
| HTTP | `httpx` | one client for REST, WFS and downloads; pooling, timeouts, auth, optional HTTP/2 |
| Config | `pydantic>=2`, `pydantic-settings` | validation, `.env` loading, prefixed env variables |
| CLI | `typer` (+ bundled `rich`) | progress bars and tables |
| Dev | `pytest`, `pytest-cov`, `ruff`, `mypy`, `pre-commit` | quality enforced by CI |

**Deliberately excluded**: `geopandas`/`pandas` (too heavy for a tile index) and a second HTTP client.
**Optional extras**: `musiva[gdal]` uses `osgeo.gdal.BuildVRT` when available; `musiva[http2]`.

---

## 4. Design by feature

### 4.1 Inspection (`musiva inspect`)
- Reads headers and metadata only (`rasterio.open`, no `read()`): CRS, transform, resolution, size, bands,
  dtype, nodata, compression, tiling, overviews, whether the file is already a COG.
- Checks that the tile set is coherent: same CRS, same resolution (with tolerance), same band count and
  dtype, aligned grids. Prints warnings and the suggested profile.
- Can also target a remote WFS layer (detection of URL fields, file formats and tile numbering).
- Text output or `--json` for automation.

### 4.2 Web-oriented preprocessing (`musiva preprocess`)
Each file is processed in a **process pool** (`ProcessPoolExecutor`, `-j/--jobs`) inside a `rasterio.Env`
with `GDAL_CACHEMAX` and `NUM_THREADS` set:

| Step | Detail |
|---|---|
| Reprojection (optional) | `WarpedVRT` to `--target-crs`, configurable resampling, `--target-res`, target-aligned pixels (`tap`) |
| Nodata / mask | nodata normalisation; for 8-bit RGB an internal mask (`GDAL_TIFF_INTERNAL_MASK`) instead of nodata 0 |
| Data type | optional conversion and rescaling (e.g. 16 → 8 bit for orthophotos) |
| Tiling | internal 512×512 (256 configurable) |
| Compression | `rgb-ortho` profile: JPEG YCbCr q85 (or WEBP); `dem`: DEFLATE/ZSTD + `PREDICTOR=3` or LERC with max error; `generic`: DEFLATE + predictor |
| Overviews | internal, levels computed from the size (down to < 512 px), `average` (RGB) / `bilinear` (DEM) resampling |
| Statistics | min/max/mean stored in the file (useful for GeoServer styles) |
| Output | tiled GeoTIFF (default) or **COG** with `--cog` (GDAL `COG` driver, single pass) |
| BigTIFF | `IF_SAFER` automatically |

Each file is written to `*.tmp` and renamed when complete. The manifest skips files already processed
with the same parameters.

### 4.3 Mosaic composition (`musiva mosaic build`)
- **Step 1, VRT**: `raster/vrt.py` builds a VRT XML with one `ComplexSource`/`SimpleSource` per tile. It
  weighs a few KB and is immediately usable for previews or in QGIS.
- **Step 2, materialisation** (optional): copy of the VRT with the `GTiff` driver (tiled, compressed,
  overviews) or the `COG` driver. GDAL works block by block, so memory stays bounded even for regional
  mosaics. `rasterio.merge.merge()` is not used because it loads the whole mosaic in RAM.
- **`granules` mode**: instead of a single file, produces the directory of preprocessed granules plus the
  `indexer.properties`, `datastore.properties` (when needed) and `*.properties` files for a GeoServer
  **ImageMosaic**. The right choice for very large areas or incremental updates.
- Handles priority on overlaps (file order / index field) and a common nodata value.

### 4.4 Tile index (`musiva index build`)
A GeoPackage (layer `tiles`) with one record per tile. **Every field maps 1:1 to a STAC Item field**
(core + `projection` and `file` extensions, and the common `bands` of STAC 1.1), so converting to STAC in T1
is just a change of serialisation:

| GPKG field | Type | STAC mapping | Notes |
|---|---|---|---|
| `item_id` | text | `id` | stable and unique: `{collection}-{tile_id}` |
| `tile_id` | text | `properties.musiva:tile_id` | from file name, configurable regex or sequence |
| `collection` | text | `collection` | mosaic/dataset id |
| `datetime` | datetime | `properties.datetime` | **required** (STAC requires it): from config (`acquired`), TIFF metadata or file date |
| `start_datetime`, `end_datetime` | datetime | same | optional, for acquisition intervals |
| `location` | text | — | relative path (ImageMosaic compatible) |
| `url` | text | `assets.data.href` | download URL from `--url-template` (e.g. `https://data.example.org/dtm/{tile_id}.tif`) |
| `media_type` | text | `assets.data.type` | `image/tiff; application=geotiff` or `…; profile=cloud-optimized` |
| `proj_code` | text | `proj:code` | e.g. `EPSG:6875` |
| `proj_shape`, `proj_transform` | text (JSON) | `proj:shape`, `proj:transform` | |
| `proj_bbox` | text (JSON) | `proj:bbox` | bbox in the native CRS |
| `bands` | text (JSON) | `assets.data.bands` | per band: `nodata`, `data_type`, `statistics`, `spatial_resolution` |
| `file_size` | int | `file:size` | |
| `file_checksum` | text | `file:checksum` | **multihash** (sha2-256), as required by the `file` extension |
| `is_cog` | bool | (derived from `media_type`) | |
| geometry | Polygon | `geometry` / `bbox` | footprint from the transform bbox (or from valid data with `--exact-footprint`) |

- Built **from metadata only** (no pixel reads), except `--exact-footprint` and the checksum, which are
  computed in parallel.
- The index CRS is configurable (default: the tiles' CRS). STAC geometry must be **WGS84**: the EPSG:4326
  footprint is always computed at build time (cheap with pyproj) and stored in `bbox_wgs84`, so the STAC
  export never re-reads the tiles.
- The schema is versioned (`schema.py`) and matches `stac/mapping.py`: a **contract test** in T0 converts a
  record to a STAC Item and validates it against the official JSON Schemas (core 1.1 + projection + file).
  If the index schema drifts from STAC, CI fails.

### 4.5 Publishing to GeoServer (`musiva publish`)
A small in-house REST client (`httpx`), with no dependency on poorly maintained third-party libraries.
Every operation is **idempotent** (GET → create or update).

| Command | Main REST endpoints |
|---|---|
| `publish mosaic --mode file --upload` | `PUT /rest/workspaces/{ws}/coveragestores/{cs}/file.geotiff?configure=first&coverageName={layer}` |
| `publish mosaic --mode file --external PATH` | `PUT …/coveragestores/{cs}/external.geotiff` (path visible to the server) |
| `publish mosaic --mode imagemosaic --external DIR` | `PUT …/coveragestores/{cs}/external.imagemosaic` + harvest `POST …/external.imagemosaic` |
| `publish index` | `PUT /rest/workspaces/{ws}/datastores/{ds}/file.gpkg?configure=all` → WFS layer |
| `publish style` | `POST /rest/workspaces/{ws}/styles` (SLD) + `PUT /rest/layers/{ws}:{layer}` (defaultStyle) |
| `server ping` | `GET /rest/about/version` (version and credentials check) |

- Common options: `--workspace` (created if missing), `--store`, `--layer`, `--title`, `--abstract`,
  `--srs`, `--style`, `--overwrite`.
- REST errors report status, URL and GeoServer's response body.
- Large uploads: a warning above a configurable threshold, suggesting `--external`.

### 4.6 GeoWebCache (`musiva cache`)
| Command | Endpoint |
|---|---|
| `cache enable LAYER --gridset EPSG:3857 --format image/png --format image/jpeg` | `PUT /gwc/rest/layers/{ws}:{layer}.xml` |
| `cache seed LAYER --zoom 0-18 [--bbox …] --threads 4` | `POST /gwc/rest/seed/{ws}:{layer}.json` (`type: seed`) |
| `cache reseed` / `cache truncate` | same endpoint, `type: reseed` / `truncate` |
| `cache status LAYER [--wait]` | `GET /gwc/rest/seed/{ws}:{layer}.json` → progress bar until the task ends |
| `cache kill LAYER` | `POST /gwc/rest/seed/{ws}:{layer}` with `kill_all` |
| (beta) `cache gridset create` | `PUT /gwc/rest/gridsets/{name}.xml` |

The image format is suggested by the profile: JPEG for orthophotos, PNG for rendered DEMs.

### 4.7 Download (`musiva download`)
- **Sources** (`transfer/sources.py`):
  - `wfs`: reads the index from a **paged WFS 2.0** layer (`count`/`startIndex`, falling back to 1.1.0) and
    filters by `--bbox`, `--aoi file.gpkg`, `--ids`, `--cql` (GeoServer CQL_FILTER). The URL field can be
    given or detected automatically.
  - `http`: URL template (`--url-template https://host/{tile_id}.tif` + `--ids` or a local index) for
    static web servers.
  - `wcs` (beta): `GetCoverage` subset on each tile footprint.
- **Engine** (`transfer/download.py`):
  - thread pool sharing one `httpx.Client` (connection reuse), `-j/--jobs` (default 4);
  - streaming to `*.part`, rename on completion; **resume** with the `Range` header when supported;
  - skips existing files when size and index checksum match; `--force` to download again;
  - retries with exponential backoff on 5xx and network errors; separate connect and read timeouts;
  - local name from `--name-template` (default `{tile_id}{ext}`), so names never collide;
  - optional ZIP extraction (`--extract`);
  - final report (done/skipped/failed) and `failed.txt` to retry only failures; non-zero exit code on
    failures (configurable).

### 4.8 Authentication (T0: Basic)
- Two separate profiles: `server` (GeoServer REST, usually admin) and `download` (public or protected
  resources).
- Credential sources, in order: `MUSIVA_SERVER_USER` / `MUSIVA_SERVER_PASSWORD` (and `MUSIVA_DOWNLOAD_*`) →
  `.env` → `~/.netrc` → `--password-stdin`. **Never** `--password` on the command line (it would end up in
  the shell history).
- `pydantic.SecretStr`: secrets never appear in logs or `--json` output.
- Basic auth over plain `http://` is refused unless `--allow-insecure-auth` is given.
- The `AuthProvider` interface is ready for token/OAuth2 in T1.

### 4.9 Declarative pipeline (`musiva run musiva.toml`)

```toml
[project]
name = "dtm-1m"
workdir = "./work"

[server]                      # credentials come from env/.netrc, never from here
url = "https://geo.example.org/geoserver"
workspace = "dtm"

[preprocess]
sources = ["./raw/*.tif"]
profile = "dem"
target_crs = "EPSG:6875"
cog = true

[mosaic]
mode = "file"                 # file | granules
output = "dtm_1m.tif"

[index]
output = "dtm_1m_index.gpkg"
url_template = "https://data.example.org/dtm/{tile_id}.tif"

[publish]
mosaic = { layer = "dtm_1m", mode = "external", style = "dem-hillshade" }
index  = { layer = "dtm_1m_index" }

[cache]
gridsets = ["EPSG:3857"]
formats  = ["image/png"]
seed     = { zoom = "0-14", threads = 4 }

# [stac]                      # T1: STAC export / publishing
# collection = "dtm-1m"
# export = "./catalog"
# api = "https://stac.example.org"
```

`musiva run musiva.toml --steps preprocess,mosaic,index,publish,cache` runs the steps in order with the
same functions as the single commands. Thanks to the manifest, a re-run redoes only what changed.

### 4.10 STAC: groundwork in T0, full support in T1

**Concept mapping**

| musiva | STAC |
|---|---|
| tile (index record) | **Item** with a `data` asset (the GeoTIFF/COG) |
| mosaic / dataset | **Collection** (spatial and temporal extent, `summaries`, `item_assets`); the single COG mosaic is a collection asset (`roles: ["data", "overview"]`) |
| published GeoServer services | Collection **links** (`rel: "wms"` / `"wmts"` / `"xyz"`, `web-map-links` extension) and the WFS index |
| GPKG index | **stac-geoparquet** (same content, columnar format) |

**Already done in T0, at almost no cost**
1. Index schema and `TileInfo` model aligned with STAC (§4.4): required `datetime`, stable `item_id`, WGS84
   footprint, multihash checksum, correct media types.
2. `stac/mapping.py`: conversion to and from STAC dicts, **with no dependencies** (no pystac in T0), plus the
   contract test with JSON Schema validation (test-only dependency).
3. Separate interfaces: `MapPublisher` (GeoServer: WMS/WMTS/WFS layers) and `CatalogPublisher` (STAC). A
   STAC API is a catalog, not a map server, and is kept apart from day one. `IndexSource` is abstract, so a
   STAC source plugs in like the others.
4. Reserved names: package `musiva.stac`, CLI group `musiva stac`, `[stac]` section in `musiva.toml`, extra
   `musiva[stac]`.

**Coming in T1** (extra `musiva[stac]` → `pystac`, `pystac-client`, `stac-geoparquet`)

| Feature | Command | Detail |
|---|---|---|
| Static catalog export | `musiva stac export INDEX -o catalog/` | Catalog + Collection + one Item per tile, relative (*self-contained*) or absolute (*absolute published*) hrefs; the JSON files can be served by any web server or bucket |
| stac-geoparquet export | `musiva stac export --format parquet` | for large catalogs and DuckDB queries |
| Publish to a STAC API | `musiva stac publish --api URL` | Transactions extension (`POST /collections`, `POST/PUT /collections/{id}/items`), batched, idempotent; reference target **stac-fastapi-pgstac** |
| Download from STAC | `musiva download --from stac --api URL --collection C --bbox … --datetime …` | search with `pystac-client` (`/search`, paged), assets fetched by the same download engine (`file:checksum` verified) |
| Inspection | `musiva inspect --stac URL` | remote Collection or Item, assets and media types |
| Enrichment | `raster`/`eo` extensions when available, links to GeoServer services in the Collection | |

**GeoServer and STAC**: GeoServer offers STAC only through a community module (OGC API STAC on top of the
OpenSearch-EO store), which is complex to set up. musiva does not depend on it: the STAC API is a separate
component (pgstac). musiva publishes maps to GeoServer and the catalog to STAC, linking the two. An adapter
for the GeoServer module can be added later as another `CatalogPublisher` implementation.

**Authentication**: T0 Basic auth also works for protected STAC APIs; tokens and OAuth2 (common for public
STAC APIs) arrive in T1 through `AuthProvider`.

### 4.11 Resulting CLI

```text
musiva inspect PATH|--wfs …          musiva publish mosaic|index|style …
musiva preprocess SRC… -o DIR        musiva cache enable|seed|reseed|truncate|status|kill …
musiva mosaic build DIR -o OUT       musiva download --from wfs|http …
musiva index build DIR -o OUT        musiva run musiva.toml [--steps …]
musiva server ping                   musiva config show   (secrets masked)
musiva info [--json]
```

Global options: `--config`, `-v/-q`, `--json`, `--no-color`. Exit codes: 0 ok, 1 error, 2 usage error,
3 completed with partial failures.

---

## 5. Performance choices

| Area | Choice |
|---|---|
| Raster mosaic | VRT + block-wise copy with the GTiff/COG driver, `NUM_THREADS=ALL_CPUS` |
| COG | native `COG` driver in a single pass |
| Preprocessing | `ProcessPoolExecutor` (one file per process), configured `GDAL_CACHEMAX` |
| Index | metadata without reading pixels; `pyogrio.raw` writing |
| WFS | pages of N features, read and written one at a time |
| Download | threads + connection pool, `Range`, `.part`, checksum-based skip |
| Re-runs | hashed manifest → only changed steps run |
| CLI start-up | lazy imports per command |
| Dependencies | rasterio + pyogrio + shapely + httpx + pydantic |

Measurable alpha targets (benchmarks in `tests/bench/` on synthetic data):
- mosaic of 400 tiles of 2000×2000 Float32 with peak RAM < 1.5 GB;
- `musiva --help` in < 300 ms;
- downloading 500 small files with `-j 8` at least 4× faster than with `-j 1`.

---

## 6. Quality, tests and CI

- **Unit tests** (no network): synthetic rasters; `httpx.MockTransport` emulating GeoServer REST, GWC and
  paged WFS responses; property tests on VRTs and footprints.
- **Integration**: GeoServer in Docker (`docker.osgeo.org/geoserver:2.27.x` or `kartoza/geoserver`) as a
  GitHub Actions `services:` container. Full path: preprocess → mosaic → publish → seed → download from the
  WFS index → checksum comparison.
- **Critical cases with dedicated tests**: tiles with different CRS, name collisions, WFS paging, timeouts,
  interrupted `.part` files.
- **CI** (`.github/workflows/ci.yml`): `ruff check`, `ruff format --check`, `mypy` (strict),
  `pytest -m "not integration"` on Linux/macOS/Windows with Python 3.11–3.13; a separate integration job on
  Linux.
- **Release** (`release.yml`): on `v*` tags → `uv build` → PyPI with Trusted Publishing (`0.1.0a1` as a
  pre-release).
- **Coverage**: 85% threshold on `src/musiva` (excluding `cli/`, covered by `CliRunner` tests).

---

## 7. AI agents and sub-agents

### Setup
1. **A single source of truth: `AGENTS.md`** at the root (the standard read by Copilot, Claude Code, Codex,
   Cursor). It holds architecture, commands (`uv run …`), conventions, glossary, GIS and security rules.
   - `CLAUDE.md` only contains `@AGENTS.md`; `.github/copilot-instructions.md` points to `AGENTS.md`, so
     nothing is duplicated.
2. **Rules enforced by tools, not prose**: ruff, mypy, pre-commit and CI check style, types and tests.
3. **Only two specialised sub-agents**, because they add context the main model lacks:
   - `geo-reviewer`: review of GIS/OGC code (CRS, nodata, grid alignment, GDAL memory use, GeoServer/GWC
     REST endpoints, credential safety). Read-only.
   - `test-author`: writes tests with synthetic rasters and `MockTransport` following the project fixtures.

   Written once in `.ai/agents/` and generated for Claude Code (`.claude/agents/`) and Copilot
   (`.github/agents/`) by `scripts/sync_agents.py`; CI fails if the copies drift.
4. **No generic agents** (orchestrator, implementer, release): the main model coordinates and the
   `release.yml` workflow releases.

### Using sub-agents during implementation
- **Phases 1–2 (foundations)**: main session, sequential. `core/`, `config/` and `http/` are contracts
  everything depends on; working on them in parallel would only create conflicts.
- **Phase 3 (independent modules)**: up to 3 sub-agents **in parallel, each in its own git worktree**:
  (a) `raster/` + `index/`, (b) `ogc/geoserver/` + `ogc/wfs.py`, (c) `transfer/`. Each has clear file
  boundaries and its own tests. The main session integrates and resolves conflicts.
- **Phase 4**: CLI and pipeline in the main session, then `geo-reviewer` on the whole diff before tagging.

---

## 8. Execution plan

| Phase | Content | Verifiable outcome |
|---|---|---|
| **0. Repository setup** ✅ | package skeleton, `musiva info`, CI, release, `AGENTS.md`, sub-agents | green CI on the skeleton |
| **1. Foundations** | `config/`, `core/` (models, errors, manifest, files, parallel, log), `http/` (client, Basic auth) | unit tests on config/auth/retry |
| **2. Contracts** | `ogc/protocols.py` (MapPublisher, CatalogPublisher, CacheManager, IndexSource), STAC-aligned index schema, `stac/mapping.py`, `TileInfo`/`RasterSpec` models, profiles | mypy strict ok; STAC contract test green; interfaces frozen |
| **3a. Raster** | `inspect`, `preprocess`, `vrt`, `mosaic`, `cog` | valid COG mosaic from synthetic tiles; RAM benchmark |
| **3b. Index** | `index/build`, `index/io` | GPKG readable by QGIS/GeoServer; every record converts to a valid STAC Item |
| **3c. GeoServer** | `rest`, `workspace`, `coverage`, `feature`, `style`, `gwc`, `publisher` | MockTransport tests + Docker integration |
| **3d. Transfer** | paged `wfs`, `wfs`/`http` sources, download engine | resume, skip, collisions, timeouts tested |
| **4. CLI + pipeline** | Typer commands, `musiva run`, `--json` | `CliRunner` tests; `examples/musiva.toml` end to end |
| **5. Docs and release** | README, `docs/cli.md`, `docs/geoserver.md`, CHANGELOG | tag `v0.1.0a1` → PyPI pre-release |

Each phase ends with atomic Conventional Commits (`feat(raster): …`, `feat(geoserver): …`), so the history
reads as an orderly story.

---

## 9. Risks and open decisions

| Topic | Risk / question | Proposal |
|---|---|---|
| Upload vs `external` | REST upload of multi-GB mosaics is slow or rejected | default `external` with a shared path; upload only below a threshold |
| ImageMosaic index | GeoServer builds its own granule index shapefile; our GPKG is a separate *distribution* index | keep them apart in T0; evaluate a shared PostGIS in T1 |
| GeoServer version | REST API differences across 2.2x | support and test 2.25+ (LTS) and the latest stable |
| GDAL in wheels | drivers missing in the future (e.g. LERC) | driver check at start-up with a clear message; `[gdal]` extra |
| National CRSs | EPSG:3003/6875 not among default GWC gridsets | custom gridsets in the beta |
| STAC 1.1 vs 1.0 | many tools and APIs are still on 1.0 (`proj:epsg`, `raster:bands`) | index based on 1.1 (`proj:code`, `bands`); T1 export with `--stac-version 1.0` |
| Licence | MIT: check dependency licence compatibility before publishing on PyPI | check before tagging |

---

## 10. Definition of Done for `0.1.0a1`

- [ ] `pip install musiva==0.1.0a1` works on Linux/macOS/Windows without a system GDAL.
- [ ] The example pipeline (`examples/musiva.toml`) runs end to end against GeoServer in Docker in CI:
      preprocess → mosaic (COG) → index → publish mosaic + index → cache seed → download from the WFS
      index, with identical checksums.
- [ ] Basic auth works for both REST and downloads, with no secrets in logs.
- [ ] The index schema passes the STAC contract test (Item 1.1 + projection + file).
- [ ] ruff, mypy strict and tests green; coverage ≥ 85%.
- [ ] README, `docs/` and `AGENTS.md` up to date.
