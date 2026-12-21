"""Huit magasins lancent `envoi.sh` ensemble sur une passerelle limitée en connexions."""

import subprocess
import sys
import time
from pathlib import Path

import maquette
import reception

codes = [str(4000 + i) for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 8)]
debit = sys.argv[2] if len(sys.argv) > 2 else "off"
maquette.noter_cle_hote()
d = Path("/tmp/saturation")
d.mkdir(exist_ok=True)
(d / f"ventes_{int(time.time())}.csv").write_bytes(b"1;2\n" * (2 << 20))
for c in codes:
    maquette.creer_magasin(c, cle_de="charge")
t = time.monotonic()
p = [subprocess.Popen(["/poc/envoi.sh", str(d)], stderr=subprocess.PIPE, text=True,
                      env=maquette.env_magasin(c, cle=Path("/cles/charge"), AGE_MIN="0s", AGE_MAX="1h", PAUSE="3", RCLONE_BWLIMIT=debit))
     for c in codes]
err = [x.communicate()[1] for x in p]
print("codes retour", [x.returncode for x in p], f"en {time.monotonic() - t:.0f} s")
print("erreurs vues", sum("ERROR" in e or "CRITICAL" in e for e in err), next((e.splitlines()[0][:200] for e in err if e), ""))
s3 = maquette.s3_admin()
print("complets", sum(reception.ecarts(s3, maquette.BUCKET, c) == {} for c in codes
                      if f"{c}/brut/empreintes.sha256" in maquette.versions(c)), "/", len(codes))
