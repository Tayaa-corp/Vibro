import itertools
import os
import time
from pathlib import Path

import maquette
import pytest

_codes = itertools.count(3001)


@pytest.fixture(scope="session", autouse=True)
def _bucket():
    maquette.preparer_bucket()
    maquette.noter_cle_hote()


@pytest.fixture(scope="session")
def s3():
    return maquette.s3_admin()


@pytest.fixture
def magasin(s3):
    """Code d'un magasin neuf. Vide son préfixe : la maquette peut avoir déjà tourné."""
    code = str(next(_codes))
    for cle, lot in maquette.versions(f"{code}/").items():
        for v in lot:
            s3.delete_object(Bucket=maquette.BUCKET, Key=cle, VersionId=v["VersionId"],
                             BypassGovernanceRetention=True)
    maquette.creer_magasin(code)
    return code


@pytest.fixture
def export(tmp_path) -> Path:
    d = tmp_path / "export"
    d.mkdir()
    return d


def ecrire(chemin: Path, contenu: bytes | str, age_s: int = 7200) -> Path:
    chemin.write_bytes(contenu.encode() if isinstance(contenu, str) else contenu)
    t = time.time() - age_s
    os.utime(chemin, (t, t))
    return chemin
