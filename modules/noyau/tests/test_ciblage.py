"""Tests de ciblage.py : carnet d'erreurs -> plan de curriculum ciblé (données synthétiques, en mémoire)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ciblage

LIGNES = [
    # famille A : abstentions répétées, bonne méthode -> calibration
    ("fam_a", "muette", "bonne méthode, pas osé", "", None),
    ("fam_a", "muette", "bonne méthode, pas osé", "", None),
    ("fam_a", "juste", "", "", None),
    # famille B : confusions avec fam_a, dont une déjà comprise (ne compte plus)
    ("fam_b", "muette", "confusion", "fam_a", None),
    ("fam_b", "muette", "confusion", "fam_a", 123.0),
    ("fam_b", "faux", "nombres mal placés", "", None),
    # famille C : que des réussites -> absente du plan
    ("fam_c", "juste", "", "", None),
]


def test_plan():
    cibles = ciblage.plan(LIGNES, familles_refusees=["fam_bloquee"])
    par = {c["famille"]: c for c in cibles}
    assert "fam_c" not in par
    a = par["fam_a"]
    assert a["erreurs_ouvertes"] == 2 and a["cause_dominante"] == "bonne méthode, pas osé"
    assert "calibration" in a["action"]
    b = par["fam_b"]
    assert b["erreurs_ouvertes"] == 2, "l'erreur comprise ne doit plus compter"
    assert b["causes"]["confusion"] == 1 and b["confondue_avec"] == "fam_a"
    assert b["cause_dominante"] == "confusion" or b["cause_dominante"] == "nombres mal placés"
    bl = par["fam_bloquee"]
    assert "mutation" in bl["action"]
    # tri : erreurs ouvertes décroissantes, la famille bloquée (0 erreur) en dernier
    assert cibles[-1]["famille"] == "fam_bloquee"


def test_lire():
    import json, sqlite3, tempfile
    from pathlib import Path as P
    with tempfile.TemporaryDirectory() as td:
        chemin = str(P(td) / "noyau.db")
        db = sqlite3.connect(chemin)
        # pas de table carnet (créée paresseusement) : lire() ne doit pas échouer
        db.execute("CREATE TABLE journal (type TEXT, detail TEXT)")
        db.execute("CREATE TABLE competences (famille TEXT, niveau INTEGER, actif INTEGER)")
        db.execute("INSERT INTO journal VALUES ('famille_refusee', ?)",
                   (json.dumps({"famille": "fam_cas", "raison": "12 cas seulement"}),))
        db.execute("INSERT INTO journal VALUES ('famille_refusee', ?)",
                   (json.dumps({"famille": "fam_erreur", "raison": "NameError: nom inconnu"}),))
        db.execute("INSERT INTO journal VALUES ('famille_refusee', ?)",
                   (json.dumps({"famille": "fam_reapprise", "raison": "5 cas seulement"}),))
        db.execute("INSERT INTO journal VALUES ('famille_refusee', ?)",
                   (json.dumps({"famille": "fam_desactivee", "raison": "7 cas seulement"}),))
        db.execute("INSERT INTO competences VALUES ('fam_reapprise', 2, 1)")
        db.execute("INSERT INTO competences VALUES ('fam_desactivee', 2, 0)")  # désactivée : plus acquise
        db.commit(), db.close()
        lignes, refusees = ciblage.lire(chemin)
        assert lignes == [], "sans table carnet, historique vide"
        assert refusees == ["fam_cas", "fam_desactivee"], refusees


if __name__ == "__main__":
    test_plan()
    test_lire()
    print("test_ciblage : OK")
