# NEXUS

Infrastructure Resilience Intelligence Platform. Models dependencies between
infrastructure assets and simulates cascading failures.

## Setup (Windows PowerShell)

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e ".[dev]"
    python -m pytest
