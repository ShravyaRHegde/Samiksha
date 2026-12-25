"""Health and non-sensitive runtime status endpoints."""

import platform
from datetime import datetime, timezone

import psutil
from fastapi import APIRouter

from samiksha.config import get_settings
from samiksha.db import check_db_health

router = APIRouter(prefix="/api/v1", tags=["Health & System"])


@router.get("/health", summary="Service and database health check")
def health_check() -> dict:
    """Return live backend liveness and SQLite connectivity status."""
    settings = get_settings()
    db_status = check_db_health()
    overall = "ok" if db_status["connected"] else "degraded"
    return {
        "status": overall,
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
    }


@router.get("/status", summary="Safe runtime configuration and resource snapshot")
def system_status() -> dict:
    """Return non-sensitive settings, memory snapshot, and honest provider state.

    NOTE: Model provider connectivity is NOT faked or assumed. Real provider
    connection checks are introduced in Stage 3.
    """
    settings = get_settings()
    vm = psutil.virtual_memory()
    db_status = check_db_health()

    return {
        "status": "ok" if db_status["connected"] else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "database": db_status,
        "config": settings.safe_public_summary(),
        "resources": {
            "ram_total_mb": round(vm.total / (1024 * 1024), 1),
            "ram_free_mb": round(vm.available / (1024 * 1024), 1),
            "ram_percent_used": vm.percent,
        },
        "providers": {
            "ollama": {
                "base_url": settings.ollama_base_url,
                "connection_checked": False,
                "status": "not_checked",
                "note": "Live provider verification will be added in Stage 3.",
            },
            "gemini": {
                "configured": settings.gemini_configured,
                "connection_checked": False,
                "status": "not_configured" if not settings.gemini_configured else "not_checked",
                "note": "Live provider verification will be added in Stage 3.",
            },
        },
    }
