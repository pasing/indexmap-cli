"""Runtime environment report: library versions and GDAL driver availability.

Heavy imports (rasterio, pyogrio, pyproj) happen inside :func:`collect` so that
importing this module, and starting the CLI, stays fast.
"""

from __future__ import annotations

import platform
import sys
from dataclasses import dataclass, field

from musiva import __version__

#: GDAL raster drivers musiva needs, with the feature that depends on each one.
REQUIRED_RASTER_DRIVERS: dict[str, str] = {
    "GTiff": "GeoTIFF read/write",
    "COG": "Cloud Optimized GeoTIFF output",
    "VRT": "streamed mosaics",
}

#: GDAL vector drivers musiva needs, with the feature that depends on each one.
REQUIRED_VECTOR_DRIVERS: dict[str, str] = {
    "GPKG": "tile index (GeoPackage)",
}


@dataclass(frozen=True)
class EnvironmentReport:
    """Versions of musiva and of the native stack it runs on."""

    musiva: str
    python: str
    platform: str
    rasterio: str
    gdal: str
    proj: str
    pyogrio: str
    missing_drivers: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        """``True`` when every required GDAL driver is available."""
        return not self.missing_drivers


def collect() -> EnvironmentReport:
    """Inspect the running environment and return an :class:`EnvironmentReport`."""
    import pyogrio
    import pyproj
    import rasterio

    with rasterio.Env() as env:
        raster_drivers = set(env.drivers())
    vector_drivers = set(pyogrio.list_drivers())

    missing = {
        name: purpose
        for name, purpose in REQUIRED_RASTER_DRIVERS.items()
        if name not in raster_drivers
    }
    missing |= {
        name: purpose
        for name, purpose in REQUIRED_VECTOR_DRIVERS.items()
        if name not in vector_drivers
    }

    return EnvironmentReport(
        musiva=__version__,
        python=sys.version.split()[0],
        platform=platform.platform(terse=True),
        rasterio=rasterio.__version__,
        gdal=rasterio.__gdal_version__,
        proj=pyproj.proj_version_str,
        pyogrio=pyogrio.__version__,
        missing_drivers=missing,
    )
