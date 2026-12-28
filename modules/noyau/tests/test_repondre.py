"""Tests de la réponse, dans un processus à part : repondre refuse de se charger à côté du professeur."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# --- Garde d'instantané public --------------------------------------------
# repondre.py (et apprendre.py, qu'il importe) dépendent de modules du
# noyau privé — perception, memoire, composer — qui ne font pas partie de
# cet instantané public. Sans eux, ce fichier ne peut pas s'exécuter : on
# le dit explicitement et on s'arrête proprement, plutôt que de laisser
# l'import échouer plus loin avec une trace. Voir modules/README.md.
try:
    import perception, memoire, composer  # noqa: F401
except ImportError:
    _MESSAGE = ("requires private-core modules not in this snapshot "
                "(perception, memoire, composer) — see modules/README.md")
    if "pytest" in sys.modules:
        import pytest
        pytest.skip(_MESSAGE, allow_module_level=True)
    print(f"SKIP test_repondre: {_MESSAGE}")
    raise SystemExit(0)

class Faux:
    """Noyau réduit : la voie simple refuse, le résolveur composé rend ce qu'on lui donne."""
    def __init__(self, direct, compose):
        self.direct, self.compose = direct, compose

    def repondre(self, q):
        return {"question": q, "reponse": self.direct, "abstention": None if self.direct else "type inconnu"}

    def composeur(self):
        return self

    def resoudre(self, q):
        return self.compose


def test_aiguillage():
    import repondre
    repondre.PAUSE = Path("/inexistant")
    from repondre import resoudre
    etape = {"texte": "t", "famille": "f", "reponse": "7"}
    c = lambda n: {"question": "q", "reponse": "7", "abstention": None, "etapes": [etape] * n, "familles_lues": ["f"] * n}
    q = "On a 3 pommes et 4 poires, combien de fruits ?"
    assert resoudre(Faux("5", c(2)), q)["reponse"] == "5"
    assert resoudre(Faux(None, c(2)), q)["reponse"] == "7"
    assert resoudre(Faux(None, c(1)), q)["reponse"] is None  # une question simple refusée ne revient pas par là
    assert resoudre(Faux(None, c(2)), "Il y a 3 pommes ?")["reponse"] is None
    assert resoudre(Faux(None, c(2)), q + " x" * 2000)["reponse"] is None
    vrai, repondre.PAUSE = repondre.PAUSE, Path(__file__)  # un fichier qui existe = résolveur à étapes en pause
    try:
        assert resoudre(Faux(None, c(2)), q)["reponse"] is None and resoudre(Faux("5", c(2)), q)["reponse"] == "5"
    finally:
        repondre.PAUSE = vrai


def test_hypothese_jamais_dans_reponse():
    import repondre
    repondre.PAUSE = Path("/inexistant")
    f = Faux(None, {"question": "q", "reponse": None, "abstention": "x", "etapes": [], "familles_lues": ["f"]})
    f.repondre = lambda q: {"question": q, "reponse": None, "abstention": "doute", "hypothese": "7", "famille": "f", "justification": "j"}
    r = repondre.resoudre(f, "On a 3 pommes et 4 poires, combien de fruits ?")
    assert r["reponse"] is None and r["hypothese"] == "7" and r["abstention"] == "doute"
    f.compose = dict(f.compose, familles_lues=["f", "g"])      # problème à étapes : l'hypothèse d'une seule étape serait fausse
    assert "hypothese" not in repondre.resoudre(f, "On a 3 pommes et 4 poires, combien de fruits ?")


def test_cle_directe():
    import perception as P
    from repondre import cle_directe
    c = lambda t: cle_directe(P.squelette(t))
    assert c("Quel est le PGCD de 84 et 120 ?") == c("Calcule le PGCD des nombres 12 et 18.")
    assert c("Quel est le PGCD de 84 et 120 ?") != c("Quel est le PPCM de 84 et 120 ?")
    assert c("Quel est le PGCD de 84 et 120 ?") != c("Quel est le PGCD de 84, 120 et 36 ?")
    assert c("Quel est le PGCD de 84 et 120 ?") != c("Quel est le carré du PGCD de 84 et 120 ?")
    assert c("Détermine le PGCD de 84 et 120.") == c("Calcule le PGCD de 84 et 120.")
    assert c("Calcule 3²") != c("Calcule 3³")
    assert c("Donne 3 et 5") is None

def test_transformations():
    from repondre import transformations as t
    assert t("Quel est le carré du PGCD de 84 et 120 ?") == {"carre"}
    assert t("Calcule la moitié de la somme, puis la racine carrée d'un nombre") == {"moitie", "racine"}
    assert not t("Une boîte contient 3 cubes rouges ; aire en centimètres carrés ; élève 3 au carré")

def test_mots_contenu_identiques():
    """La règle calibrée par l'encodeur et celle appliquée en réponse comptent les mêmes mots."""
    import ast, re, unicodedata
    import perception as P
    from repondre import mots_contenu
    src = (Path(__file__).resolve().parents[3] / "memory/reconnaissance/setfit_eval.py").read_text()
    f = next(x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name == "mots_contenu")
    ns = {"re": re, "unicodedata": unicodedata}
    exec(compile(ast.Module([f], []), "setfit_eval", "exec"), ns)
    for q in ("Détermine l’aire d'un trapèze de bases 6 et 10", "Où vont 3 élèves ? u₃ = 5"):
        sq = P.squelette(q)
        assert mots_contenu(sq) == ns["mots_contenu"]("query: " + sq) and mots_contenu(sq)


def test_nb_donnees_identique():
    """La validation de l'encodeur et la réponse comptent les données de la même façon."""
    import ast, re
    import perception as P
    from repondre import nb_donnees
    src = (Path(__file__).resolve().parents[3] / "memory/reconnaissance/setfit_eval.py").read_text()
    f = next(x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name == "nb_donnees")
    ns = {"re": re}
    exec(compile(ast.Module([f], []), "setfit_eval", "exec"), ns)
    for q in ("Résous 3 x + 5 = 20 et 2 x - y = 1.", "Quel est le PGCD de 84 et 120 ?", "Calcule (2 + 3 i)(1 + i)."):
        sq = P.squelette(q)
        assert nb_donnees(sq) == ns["nb_donnees"]("query: " + sq) == len(P.contextes(q)) > 0


def test_echelle_identique():
    """Le score corrigé de l'échelle de la famille est le même en validation et en réponse ; sans échelle, inchangé."""
    import ast
    import numpy as np
    from repondre import score_corrige
    src = (Path(__file__).resolve().parents[3] / "memory/reconnaissance/setfit_eval.py").read_text()
    fs = [x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name in ("score_corrige", "echelles")]
    ns = {"np": np, "ALPHA": 0.5}
    exec(compile(ast.Module(fs, []), "setfit_eval", "exec"), ns)
    rout = {"alpha": 0.5, "echelle": {"a": 0.80, "b": 0.90}, "echelle_ref": 0.86}
    for f in ("a", "b", "inconnue"):
        assert abs(score_corrige(0.88, f, rout) - ns["score_corrige"](0.88, rout["echelle"].get(f), 0.86)) < 1e-12
    assert score_corrige(0.88, "a", rout) > 0.88 > score_corrige(0.88, "b", rout) and score_corrige(0.88, "a", {}) == 0.88
    g = np.eye(4)[[0, 0, 1, 1, 2]] + 0.01; g /= np.linalg.norm(g, axis=1, keepdims=True)
    ech, ref = ns["echelles"](g, ["x", "x", "y", "y", "z"])
    assert set(ech) == {"x", "y"} and abs(ech["x"] - 1) < 1e-6 and ref == np.median(list(ech.values()))


def test_seuil_des_cours():
    import calcul
    o = calcul.cours_ouvert
    assert o(0.975, False) and not o(0.94, False) and o(0.94, True) and not o(0.92, True)


def test_demandes_multiples():
    """Une seconde question sur le résultat de la première ne doit pas recevoir la réponse de la première."""
    from composer import RAPPEL, demandes
    deux = ("Détermine le plus petit entier strictement positif qui soit à la fois multiple de 9 et de 12. "
            "Quelle est la somme de tous les diviseurs positifs de cet entier, à l'exclusion de l'entier lui-même ?")
    assert demandes(deux) == 2 and RAPPEL.search(deux)
    assert demandes("Quel est le PGCD de 84 et 120 ?") == 1


def test_roles_incertains():
    """Une étape dont les nombres ont un rôle incertain (4 puissance 6 ou 6 puissance 4) bloque la réponse composée."""
    import composer
    def lecture(sur):
        e = {"texte": "t", "famille": "f", "valeur": 7, "score": 0.98, "marge": 0.2, "etranger": 0, "role": 0, "lp": -0.1,
             "neufs": 0, "roles_surs": sur}
        c = composer.Composeur.__new__(composer.Composeur)
        c.r, c.lectures = dict(composer.REGLAGE), lambda q: [(-0.2, "7", (e, e))]
        return c.resoudre("q")
    assert lecture(True)["reponse"] == "7"
    assert lecture(False)["reponse"] is None and "rôle" in lecture(False)["abstention"]


def test_mot_neuf_score_faible():
    """« le PGCD » lu comme PPCM (famille jumelle inconnue) : mot jamais vu dans la famille et score faible, abstention."""
    import composer
    def lecture(neufs, score):
        e = {"texte": "t", "famille": "f", "valeur": 7, "score": score, "marge": 0.2, "etranger": 0, "role": 0, "lp": -0.1,
             "neufs": neufs, "roles_surs": True}
        c = composer.Composeur.__new__(composer.Composeur)
        c.r, c.lectures = dict(composer.REGLAGE), lambda q: [(-0.2, "7", (e, e))]
        return c.resoudre("q")
    assert lecture(0, 0.98)["reponse"] == "7" and lecture(1, 0.98)["reponse"] == "7"
    r = lecture(1, 0.93)
    assert r["reponse"] is None and "jamais vu" in r["abstention"]


def test_renvoi_garde_operation():
    """« le reste du carré de cette somme » : seul « cette somme » est remplacé, le carré reste à faire."""
    import re, composer
    c = composer.Composeur.__new__(composer.Composeur)
    c._grandeur = lambda f: (re.compile("a^"), set())
    t = "Additionne les entiers de 1 à 10. Calcule le reste du carré de cette somme modulo 21."
    r = list(c.reduits(t, 0, t.index(". Calcule"), "55", "f"))
    assert any("de 55 puissance 2 modulo 21" in x for x in r) and not any("reste de 55 modulo" in x for x in r)


if __name__ == "__main__":
    test_aiguillage()
    test_cle_directe()
    test_transformations()
    test_mots_contenu_identiques()
    test_seuil_des_cours()
    test_nb_donnees_identique()
    test_mot_neuf_score_faible()
    test_demandes_multiples()
    test_roles_incertains()
    test_renvoi_garde_operation()
    test_echelle_identique()
    print("11 tests réussis")
