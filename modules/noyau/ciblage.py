"""Carnet d'erreurs -> curriculum ciblé : transforme les échecs consignés en plan d'entraînement actionnable.

Sources (lecture seule, jamais un examen scellé — progression.py : « Jamais un examen scellé ici ») :
- la table `carnet` de la mémoire du noyau (une ligne par question d'entraînement : famille, issue, cause,
  famille confondue, marque « compris ») ;
- le journal (`famille_refusee`) pour les familles jamais apprises faute de cas.

progression.choisir() exploite déjà le carnet pour prioriser les séances, et progression.confusions() pour
le professeur. Ce qui manquait : une vue d'ensemble, par famille, qui dise QUOI travailler et COMMENT —
c'est le plan produit ici, en JSON, consommable par la boucle ou simplement lu par un humain :

- cause « confusion » dominante        -> formulations contrastées avec la famille confondue ;
- cause « bonne méthode, pas osé »     -> problème d'abstention : cas de calibration (rôles et seuils),
                                          pas de nouveaux exercices de méthode ;
- cause « énoncé mal lu » / « nombres mal placés » -> formulations variées + rôles des emplacements ;
- famille refusée faute de cas        -> génération de cas par mutation (mutation.py) puis réapprentissage.

Usage : python -B ciblage.py [--db chemin/noyau.db] [--sortie chemin.json]
"""
import argparse, json, sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ACTIONS = {
    "confusion": "formulations contrastees avec la famille confondue",
    "bonne méthode, pas osé": "calibration (abstention) : cas de roles et seuils, pas de methode nouvelle",
    "bonne méthode, énoncé mal lu": "formulations variees supplementaires",
    "nombres mal placés": "travail des roles des emplacements",
}


def plan(lignes_carnet, familles_refusees=()):
    """lignes_carnet : [(famille, issue, cause, autre, compris)] ; familles_refusees : [fid].

    Renvoie une liste de cibles triée par nombre d'erreurs ouvertes décroissant.
    """
    par_famille = {}
    for famille, issue, cause, autre, compris in lignes_carnet:
        c = par_famille.setdefault(famille, {"famille": famille, "questions": 0, "erreurs_ouvertes": 0,
                                             "causes": Counter(), "confondue_avec": Counter(),
                                             "issues": Counter()})
        c["questions"] += 1
        c["issues"][issue] += 1
        if cause and compris is None:
            c["erreurs_ouvertes"] += 1
            c["causes"][cause] += 1
            if cause == "confusion" and autre:
                c["confondue_avec"][autre] += 1
    cibles = []
    for c in par_famille.values():
        if not c["erreurs_ouvertes"]:
            continue
        cause_dominante = c["causes"].most_common(1)[0][0]
        cible = {"famille": c["famille"], "questions": c["questions"],
                 "erreurs_ouvertes": c["erreurs_ouvertes"],
                 "issues": dict(c["issues"]), "causes": dict(c["causes"]),
                 "cause_dominante": cause_dominante,
                 "action": ACTIONS.get(cause_dominante, "seance d'entrainement prioritaire")}
        if c["confondue_avec"]:
            cible["confondue_avec"] = c["confondue_avec"].most_common(1)[0][0]
        cibles.append(cible)
    for fid in familles_refusees:
        if fid not in par_famille:
            cibles.append({"famille": fid, "questions": 0, "erreurs_ouvertes": 0, "causes": {},
                           "cause_dominante": "famille refusee faute de cas",
                           "action": "generation de cas par mutation (mutation.py) puis reapprentissage"})
    cibles.sort(key=lambda c: (-c["erreurs_ouvertes"], c["famille"]))
    return cibles


def lire(db_chemin):
    db = sqlite3.connect(f"file:{db_chemin}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        # la table carnet est créée paresseusement (progression._db) : une mémoire qui n'a pas encore
        # eu de séance d'entraînement n'en a pas — historique vide, pas une erreur
        lignes = db.execute("SELECT famille, issue, cause, autre, compris FROM carnet").fetchall() \
            if "carnet" in tables else []
        refusees = []
        for (detail,) in db.execute("SELECT detail FROM journal WHERE type='famille_refusee'"):
            d = json.loads(detail)
            fid, raison = d.get("famille"), d.get("raison") or ""
            # seuls les refus faute de cas (« N cas seulement ») relèvent de la mutation ; une erreur
            # d'exécution du code du professeur (raison = l'erreur) est un autre problème, à traiter ailleurs
            if fid and raison.endswith("cas seulement") and fid not in refusees:
                refusees.append(fid)
        # une famille refusée puis apprise depuis ne doit plus apparaître comme bloquée ; une compétence
        # désactivée depuis (actif=0, cf. outils/reverifier.py) ne compte plus comme acquise
        acquises = {f for (f,) in db.execute(
            "SELECT famille FROM competences WHERE niveau IS NOT NULL AND actif=1")} \
            if "competences" in tables else set()
        refusees = [f for f in refusees if f not in acquises]
    finally:
        db.close()
    return lignes, refusees


def main():
    ap = argparse.ArgumentParser(description="Plan de curriculum ciblé depuis le carnet d'erreurs")
    ap.add_argument("--db", default=str(Path(__file__).resolve().parent / "etat" / "noyau.db"))
    ap.add_argument("--sortie", default=None, help="fichier JSON de sortie (défaut : stdout)")
    a = ap.parse_args()
    lignes, refusees = lire(a.db)
    cibles = plan(lignes, refusees)
    texte = json.dumps({"cibles": cibles,
                        "resume": {"familles_avec_erreurs_ouvertes":
                                   sum(1 for c in cibles if c["erreurs_ouvertes"]),
                                   "erreurs_ouvertes_total": sum(c["erreurs_ouvertes"] for c in cibles),
                                   "familles_refusees_faute_de_cas":
                                   sum(1 for c in cibles if c["cause_dominante"] == "famille refusee faute de cas")}},
                       ensure_ascii=False, indent=1)
    if a.sortie:
        Path(a.sortie).write_text(texte, encoding="utf-8")
    print(texte)


if __name__ == "__main__":
    main()
