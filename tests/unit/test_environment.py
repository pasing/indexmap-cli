"""Tests for the runtime environment report."""

from musiva.core.environment import (
    REQUIRED_RASTER_DRIVERS,
    REQUIRED_VECTOR_DRIVERS,
    EnvironmentReport,
    collect,
)


def test_collect_finds_all_required_drivers() -> None:
    report = collect()
    assert report.ok, f"missing GDAL drivers: {report.missing_drivers}"


def test_report_not_ok_when_a_driver_is_missing() -> None:
    report = EnvironmentReport(
        musiva="0",
        python="3",
        platform="x",
        rasterio="1",
        gdal="3",
        proj="9",
        pyogrio="0",
        missing_drivers={"COG": "Cloud Optimized GeoTIFF output"},
    )
    assert not report.ok


def test_required_drivers_cover_t0_formats() -> None:
    assert {"GTiff", "COG", "VRT"} <= REQUIRED_RASTER_DRIVERS.keys()
    assert "GPKG" in REQUIRED_VECTOR_DRIVERS
