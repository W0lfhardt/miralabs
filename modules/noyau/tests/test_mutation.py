"""Tests de mutation.py : génération de cas par mutation pour les familles au générateur trop étroit.

Le bac à sable est remplacé par un faux qui reproduit sa sémantique « points » : l'oracle du code de la
famille est évalué sur chaque point imposé, les points en erreur sont ignorés, les autres retenus.
"""
import itertools, math, random, sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mutation


def faux_bac(taches, delai=300):
    sortie = {}
    for t in taches:
        res = {"id": t["id"], "instances": [], "erreur": None}
        espace = {"math": math, "itertools": itertools, "Fraction": Fraction, "random": random}
        try:
            exec(compile(t["code"], "famille", "exec"), espace)
            if "points" in t:
                import signal
                def _delai(*_):
                    raise TimeoutError("délai")
                signal.signal(signal.SIGALRM, _delai)
                for p in t["points"]:
                    signal.alarm(2)
                    try:
                        r = espace["oracle"](**p)
                    except TimeoutError:
                        res["erreur"] = "TimeoutError: délai (comme le bac à sable)"
                        break
                    except Exception:
                        continue
                    finally:
                        signal.alarm(0)
                    if isinstance(r, Fraction) and r.denominator == 1:
                        r = r.numerator
                    res["instances"].append({"p": p, "r": r})
            else:
                rng = random.Random(t["graine"])
                vus = set()
                essais = 0
                while len(res["instances"]) < t["n"] and essais < t["n"] * 6:
                    essais += 1
                    p = espace["generer"](rng)
                    cle = tuple(sorted(p.items()))
                    if cle in vus:
                        continue
                    vus.add(cle)
                    res["instances"].append({"p": p, "r": espace["oracle"](**p)})
        except Exception as e:
            res["erreur"] = f"{type(e).__name__}: {e}"
        sortie[t["id"]] = res
    return sortie


FAM_ARRANGEMENTS = {
    "id": "arrangements_test", "emplacements": ["n", "k"],
    "code": ("def generer(rng):\n    n = rng.randint(5, 10)\n    k = rng.randint(2, 5)\n"
             "    return {'n': n, 'k': k}\n\n"
             "def oracle(n, k):\n    return sum(1 for _ in itertools.permutations(range(n), k))"),
    "indice": "(perm n k)",
}

FAM_PHI = {
    "id": "phi_test", "emplacements": ["n"],
    "code": ("def generer(rng):\n    return {'n': rng.randint(2, 60)}\n\n"
             "def oracle(n):\n    return sum(1 for k in range(1, n + 1) if math.gcd(k, n) == 1)"),
    "indice": "(phi n)",
}


def graines(famille, n=600):
    return faux_bac([{"id": famille["id"], "code": famille["code"], "graine": 1000, "n": n}])[famille["id"]]


def test_points_mutes_deterministes_et_nouveaux():
    g = graines(FAM_PHI)
    a = mutation.points_mutes(g["instances"], ["n"], graine=7)
    b = mutation.points_mutes(g["instances"], ["n"], graine=7)
    assert a == b, "même graine -> mêmes points"
    vus = {i["p"]["n"] for i in g["instances"]}
    assert all(p["n"] not in vus for p in a), "aucun point déjà vu"
    assert all(set(p) == {"n"} for p in a)


def test_completer_depasse_le_seuil():
    g = graines(FAM_ARRANGEMENTS)
    assert len(g["instances"]) == 24, f"support attendu 24, obtenu {len(g['instances'])}"
    complet, stats = mutation.completer(FAM_ARRANGEMENTS, g["instances"], executer=faux_bac)
    assert stats["avant"] == 24
    # L'oracle énumère les permutations : son coût borne le nombre de cas atteignables (les points trop
    # chers expirent dans le bac à sable). On exige un gain massif (>= 6x), pas un chiffre magique.
    assert len(complet) >= 150, f"gain insuffisant : {len(complet)} cas"
    cles = [tuple(sorted(i["p"].items())) for i in complet]
    assert len(set(cles)) == len(cles), "cas distincts"
    # chaque cas complété concorde avec l'oracle recalculé indépendamment
    for inst in complet:
        p = inst["p"]
        attendu = sum(1 for _ in itertools.permutations(range(p["n"]), p["k"]))
        assert inst["r"] == attendu, f"oracle contredit sur {p}"
    assert complet[:24] == g["instances"], "les cas d'origine restent en tête, inchangés"


def test_completer_famille_deja_large():
    g = graines(FAM_PHI)
    complet, stats = mutation.completer(FAM_PHI, g["instances"], executer=faux_bac)
    assert len(complet) >= mutation.SEUIL
    div = mutation.diversite(complet, ["n"])
    assert div["cas_distincts"] == len(complet)
    assert div["couverture"]["n"] == len(complet)  # un seul emplacement : chaque cas est une valeur de n


def test_garde_fou_indice():
    # oracle volontairement faux hors de l'enveloppe du générateur : les mutants doivent être écartés
    fam = dict(FAM_PHI)
    fam["code"] = ("def generer(rng):\n    return {'n': rng.randint(2, 60)}\n\n"
                   "def oracle(n):\n    return sum(1 for k in range(1, n + 1) if math.gcd(k, n) == 1) if n <= 60 else 999")
    g = graines(fam)
    complet, stats = mutation.completer(fam, g["instances"], executer=faux_bac)
    assert stats["ecartes_indice"] > 0, "les points où l'oracle contredit l'indice doivent être écartés"
    assert all(inst["p"]["n"] <= 60 for inst in complet), "aucun cas hors domaine concordant ne doit passer"


def test_garde_fou_lisibilite_sans_indice():
    # sans indice : un mutant dont la réponse dépasse LIM_BITS (illisible par le DSL) doit être écarté,
    # même si le bac à sable l'accepte — l'apprenant ne pourrait pas le représenter
    import dsl
    fam = {"id": "croissance_test", "emplacements": ["n"],
           "code": ("def generer(rng):\n    return {'n': rng.randint(2, 10)}\n\n"
                    "def oracle(n):\n    return 10 ** (n * n)")}
    g = graines(fam)
    complet, stats = mutation.completer(fam, g["instances"], cible=2000, executer=faux_bac)
    assert stats["ecartes_indice"] > 0, "les réponses illisibles doivent être écartées, indice ou pas"
    for inst in complet:
        dsl.lire_valeur(inst["r"])  # ne doit pas lever


if __name__ == "__main__":
    test_points_mutes_deterministes_et_nouveaux()
    test_completer_depasse_le_seuil()
    test_completer_famille_deja_large()
    test_garde_fou_indice()
    test_garde_fou_lisibilite_sans_indice()
    print("test_mutation : OK")
