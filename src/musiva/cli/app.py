"""Root of the ``musiva`` command-line interface."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Annotated

import typer

from musiva import __version__

app = typer.Typer(
    name="musiva",
    help="Build raster mosaics and tile indexes, publish them to OGC servers, download tiles.",
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"musiva {__version__}")
        raise typer.Exit


@app.callback()
def root(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """musiva: mosaics, tile indexes and OGC publishing."""


@app.command()
def info(
    as_json: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Show library versions and check the GDAL drivers musiva needs."""
    from musiva.core.environment import collect

    report = collect()
    if as_json:
        typer.echo(json.dumps({**asdict(report), "ok": report.ok}, indent=2))
    else:
        for key in ("musiva", "python", "platform", "rasterio", "gdal", "proj", "pyogrio"):
            typer.echo(f"{key:<9}: {getattr(report, key)}")
        if report.ok:
            typer.secho("drivers  : all required GDAL drivers available", fg=typer.colors.GREEN)
        for name, purpose in report.missing_drivers.items():
            typer.secho(f"missing  : {name} (needed for {purpose})", fg=typer.colors.RED, err=True)
    if not report.ok:
        raise typer.Exit(code=1)


def main() -> None:
    """Console-script entry point."""
    app()
