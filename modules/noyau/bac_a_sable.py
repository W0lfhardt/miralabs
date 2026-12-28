"""Exécution du code écrit par le professeur (générateurs et oracles par définition).

Conteneur python:3.12-alpine sans réseau, système de fichiers en lecture seule, utilisateur nobody,
1 CPU, 512 Mo, 64 processus, délai global. Le code n'a accès à rien d'autre que son propre texte.
"""
import json, subprocess, tempfile
from pathlib import Path

IMAGE = "python:3.12-alpine"

EXECUTEUR = r'''
import json, random, signal, sys, math, itertools, functools, fractions
from fractions import Fraction
def delai(*_): raise TimeoutError("délai")
signal.signal(signal.SIGALRM, delai)
def entier(v):
    return isinstance(v, int) and not isinstance(v, bool)
def exact(r, listes):
    if isinstance(r, Fraction):
        return f"{r.numerator}/{r.denominator}" if r.denominator != 1 else r.numerator
    if isinstance(r, float):
        if not r.is_integer():
            raise ValueError("oracle non exact (flottant)")
        return int(r)
    if listes and isinstance(r, (list, tuple)) and len(r) <= 2000:
        return [exact(x, False) for x in r]
    if not isinstance(r, (int, bool, str)):
        raise ValueError("type de réponse non pris en charge")
    return r
taches = json.load(open("/w/taches.json"))
for t in taches:
    res = {"id": t["id"], "instances": [], "erreur": None}
    try:
        espace = {"__name__": "famille", "math": math, "itertools": itertools, "functools": functools,
                  "Fraction": Fraction, "fractions": fractions, "random": random}
        exec(compile(t["code"], "famille", "exec"), espace)
        gen, ora = espace["generer"], espace["oracle"]
        rng = random.Random(t["graine"])
        vus = set()
        essais = 0
        points = t.get("points")
        cible = len(points) if points is not None else t["n"]
        while len(res["instances"]) < cible and essais < cible * 6:
            essais += 1
            signal.alarm(2)
            try:
                if points is not None:
                    if essais > len(points):
                        break
                    p = points[essais - 1]
                else:
                    p = gen(rng)
                cle = json.dumps(p, sort_keys=True)
                if cle in vus and points is None:
                    continue
                if points is not None:
                    # points imposés (épreuve élargie) : un point hors du domaine de l'oracle est ignoré
                    try:
                        r = ora(**p)
                    except TimeoutError:
                        raise
                    except Exception:
                        continue
                else:
                    r = ora(**p)
            finally:
                signal.alarm(0)
            vus.add(cle)
            listes = t.get("listes", False)  # domaine programmation : listes d'entiers en entrée et en sortie
            try:
                r = exact(r, listes)
            except ValueError:
                if points is not None:
                    continue
                raise
            if any(not entier(v) and not (listes and isinstance(v, list) and len(v) <= 200 and all(map(entier, v)))
                   for v in p.values()):
                raise ValueError("paramètres non entiers")
            res["instances"].append({"p": p, "r": r})
    except BaseException as e:
        res["erreur"] = (type(e).__name__ + ": " + str(e))[:300]
    print(json.dumps(res), flush=True)
'''


def executer(taches, delai=300):
    """taches : [{id, code, graine, n}] -> {id: {instances, erreur}}"""
    import guichet
    if guichet.ACTIF:
        sortie = {}
        for i in range(0, len(taches), 60):  # le guichet refuse plus de 64 tâches par demande
            sortie.update(guichet.appeler("bac_a_sable", {"taches": taches[i:i + 60], "delai": delai}, delai))
        return sortie
    with tempfile.TemporaryDirectory(prefix="bac-") as d:
        Path(d, "taches.json").write_text(json.dumps(taches))
        Path(d, "executeur.py").write_text(EXECUTEUR)
        Path(d).chmod(0o755)
        for f in Path(d).iterdir():
            f.chmod(0o644)
        cmd = ["docker", "run", "--rm", "--network", "none", "--read-only", "--user", "65534:65534",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "512m",
               "--cpus", "1", "--pids-limit", "64", "-v", f"{d}:/w:ro", IMAGE,
               "python", "-I", "-B", "/w/executeur.py"]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=delai)
    sortie = {}
    for ligne in p.stdout.splitlines():
        try:
            r = json.loads(ligne)
            sortie[r["id"]] = r
        except (ValueError, KeyError):
            continue
    for t in taches:
        sortie.setdefault(t["id"], {"id": t["id"], "instances": [], "erreur": "aucune sortie : " + p.stderr[-200:]})
    return sortie
