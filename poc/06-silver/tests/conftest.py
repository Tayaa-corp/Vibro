import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ingestion import bronze

DONNEES = Path("/data")


def dbt(*args: str) -> str:
    r = subprocess.run(["dbt", "--no-use-colors", *args], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    return r.stdout


@pytest.fixture(scope="session")
def ch():
    client = bronze.connexion()
    for base in ("bronze", "staging", "silver"):
        client.command(f"DROP DATABASE IF EXISTS {base}")
    bronze.creer_tables(client)
    dbt("seed")
    return client


@pytest.fixture(scope="session")
def lignes(ch):
    """Interroge Silver et rend les lignes."""
    return lambda sql, **p: ch.query(sql, parameters=p).result_rows
