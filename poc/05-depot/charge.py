"""Envoi simultané de N magasins. Un processus, une connexion SSH par magasin.

Exemple : python charge.py --magasins 762 --mo 8 --simultanes 762 --debit-ko 500
"""

import argparse
import asyncio
import json
import statistics
import time

import asyncssh
import maquette

ap = argparse.ArgumentParser()
ap.add_argument("--magasins", type=int, default=762)
ap.add_argument("--mo", type=float, default=8, help="taille du fichier de chaque magasin")
ap.add_argument("--simultanes", type=int, default=762)
ap.add_argument("--debit-ko", type=float, default=0, help="débit par magasin, en Ko/s ; 0 = sans limite")
ap.add_argument("--part-mo", type=int, default=5)
ap.add_argument("--concurrence", type=int, default=1, help="upload_concurrency de SFTPGo")
ap.add_argument("--nettoyer", action="store_true", help="supprime les objets du test ensuite")
a = ap.parse_args()

BLOC = b"MAG_BELAIR-20251001-00001;MAG_BELAIR;01/10/2025;10:39;12;022;3024500116457;X;1;2,93\n" * 6200  # environ 540 Ko : le client SFTP envoie ses paquets en rafale
CODES = [str(5000 + i) for i in range(a.magasins)]
NOM = f"charge_{int(time.time())}.csv"


async def un(code: str, porte: asyncio.Semaphore) -> tuple[float, float, str]:
    async with porte:
        t0 = time.monotonic()
        try:
            async with asyncssh.connect("sftpgo", 2022, username=code, client_keys=["/cles/charge"],
                                        known_hosts=None, login_timeout=120, connect_timeout=120,
                                        keepalive_interval=15) as c:
                async with c.start_sftp_client() as f:
                    t1 = time.monotonic()
                    await f.makedirs("/brut", exist_ok=True)
                    reste = int(a.mo * (1 << 20))
                    async with f.open("/brut/" + NOM, "wb") as h:
                        t2, envoye = time.monotonic(), 0
                        while reste > 0:
                            n = min(reste, len(BLOC))
                            await h.write(BLOC[:n])
                            reste, envoye = reste - n, envoye + n
                            if a.debit_ko:
                                await asyncio.sleep(max(0, t2 + envoye / (a.debit_ko * 1024) - time.monotonic()))
            return t1 - t0, time.monotonic() - t0, ""
        except Exception as e:  # noqa: BLE001 : on compte les échecs, on ne s'arrête pas
            return 0, time.monotonic() - t0, f"{type(e).__name__}: {e}"


async def tous():
    porte = asyncio.Semaphore(a.simultanes)
    return await asyncio.gather(*(un(c, porte) for c in CODES))


h = maquette._entetes()
for i, c in enumerate(CODES):
    if i % 300 == 0:
        h = maquette._entetes()
    maquette.creer_magasin(c, h, cle_de="charge", part_mo=a.part_mo, concurrence=a.concurrence)

t = time.monotonic()
res = asyncio.run(tous())
duree = time.monotonic() - t
ok = [r for r in res if not r[2]]
s3 = maquette.s3_admin()
attendu, complets, objets = int(a.mo * (1 << 20)), 0, []
for c in CODES:
    for v in maquette.versions(f"{c}/brut/{NOM}").get(f"{c}/brut/{NOM}", []):
        complets += v["Size"] == attendu
        objets.append((v["Key"], v["VersionId"]))
q = lambda xs, p: round(sorted(xs)[min(len(xs) - 1, int(len(xs) * p))], 2) if xs else None  # noqa: E731
print(json.dumps({
    "magasins": a.magasins, "simultanes": a.simultanes, "mo": a.mo, "part_mo": a.part_mo,
    "concurrence": a.concurrence, "debit_ko": a.debit_ko, "duree_s": round(duree, 1),
    "go": round(len(ok) * a.mo / 1024, 2), "mo_s": round(len(ok) * a.mo / duree, 1),
    "echecs": len(res) - len(ok), "complets_s3": complets, "tronques_s3": len(objets) - complets,
    "connexion_mediane_s": round(statistics.median([r[0] for r in ok]), 2) if ok else None,
    "connexion_p95_s": q([r[0] for r in ok], .95), "erreurs": sorted({r[2][:120] for r in res if r[2]})[:3],
}, ensure_ascii=False))
if a.nettoyer:
    for k, v in objets:
        s3.delete_object(Bucket=maquette.BUCKET, Key=k, VersionId=v, BypassGovernanceRetention=True)
