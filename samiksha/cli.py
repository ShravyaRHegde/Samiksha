"""Samiksha CLI (Foundation stub — full commands implemented in Stage 11)."""

import json

import click

from samiksha.config import get_settings
from samiksha.db import check_db_health, init_db


@click.group()
@click.version_option(version=get_settings().app_version, prog_name="samiksha")
def cli() -> None:
    """Samiksha — Reproducible Adversarial Stress-Testing & Grounded Verification."""


@cli.command()
def status() -> None:
    """Show safe runtime configuration and database health (no model inference)."""
    settings = get_settings()
    settings.ensure_runtime_dirs()
    init_db()
    payload = {
        "database": check_db_health(),
        "config": settings.safe_public_summary(),
    }
    click.echo(json.dumps(payload, indent=2))


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
