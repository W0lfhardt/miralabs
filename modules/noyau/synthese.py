"""Induction de programmes par énumération ascendante avec équivalence observationnelle.

Le plus petit programme cohérent avec les exemples est retenu (biais d'Occam). Les compétences
déjà apprises sont proposées comme opérations (transfert). Le coût compte les évaluations.
"""
from itertools import product
from fractions import Fraction
from dsl import OPS, Erreur, norm, evaluer

CORPS_UN = ("carre", "premier", "pair", "fact", "ndiv", "phi")
CORPS_BIN = ("add", "sub", "mul", "div", "puis", "mod", "pgcd", "divise", "egal", "inf", "infeg")


def corps_candidats(arite, constantes=(1, 2)):
    """Corps de boucle de taille <= 3 sur la variable liée, les arguments et de petites constantes."""
    feuilles = [("var",)] + [("arg", i) for i in range(arite)] + [("cst", c) for c in constantes]
    out = [(1, f) for f in feuilles if f[0] == "var"]
    for op in CORPS_UN:
        out.append((2, (op, ("var",))))
    for op in CORPS_BIN:
        for a in feuilles:
            for b in feuilles:
                if ("var",) not in (a, b) or a == b:
                    continue
                if OPS[op][3] and a > b:
                    continue
                out.append((3, (op, a, b)))
    return out


def candidats_lieurs(xs, arite, budget_restant):
    """(taille, programme, vecteur) pour somme/produit/compte/iterer avec bornes simples,
    et carte/filtre/compte_si sur les arguments de type liste."""
    m = len(xs)
    listes = [i for i in range(arite) if all(isinstance(x[i], tuple) for x in xs)]
    nombres = [i for i in range(arite) if i not in listes]
    out, cout = [], 0
    for li in listes:
        for tc, corps in corps_candidats(len(xs[0]), constantes=(0, 1, 2)):
            if any(e == ("arg", li) for e in corps[1:]):
                continue
            for lieur in ("carte", "filtre", "compte_si"):
                prog = (lieur, corps, ("arg", li))
                cout += m * 20
                if cout > budget_restant:
                    return out, cout
                try:
                    vec = tuple(evaluer(prog, x) for x in xs)
                except ERREURS:
                    continue
                out.append((tc + 2, prog, vec))
    if not nombres:
        return out, cout
    bornes_bas = [("cst", 0), ("cst", 1)] + [("arg", i) for i in nombres]
    bornes_haut = [("arg", i) for i in nombres]
    for tc, corps in corps_candidats(arite):
        if any(e[0] == "arg" and e[1] in listes for e in corps[1:] if isinstance(e, tuple)):
            continue
        for lieur in ("somme", "produit", "compte", "iterer"):
            for lo in bornes_bas:
                for hi in bornes_haut:
                    if lo == hi:
                        continue
                    prog = (lieur, corps, lo, hi)
                    cout += m * 30
                    if cout > budget_restant:
                        return out, cout
                    try:
                        vec = tuple(evaluer(prog, x) for x in xs)
                    except ERREURS:
                        continue
                    out.append((tc + 3, prog, vec))
    return out, cout

ERREURS = (Erreur, ZeroDivisionError, OverflowError, ValueError, TypeError, RecursionError)


def _type(vec):
    if all(isinstance(v, bool) for v in vec):
        return "b"
    if vec and all(isinstance(v, tuple) for v in vec):
        return "l"
    if not any(isinstance(v, (bool, tuple)) for v in vec):
        return "n"
    return None


def _partitions(total, parts):
    if parts == 1:
        if total >= 1:
            yield (total,)
        return
    for i in range(1, total - parts + 2):
        for reste in _partitions(total - i, parts - 1):
            yield (i,) + reste


def synthetiser(exemples, arite, biblio=None, signatures=None, taille_max=9, budget=400_000,
                constantes=(0, 1, 2, 3, 10, 100), interdits=()):
    """exemples : [(args, sortie)]. signatures : {nom: (arite, type_retour)} des compétences apprises."""
    xs = [tuple(a) for a, _ in exemples]
    cible = tuple(norm(y) for _, y in exemples)
    typ_cible = _type(cible)
    m = len(xs)
    banques = {}
    vus = set()
    index_n = {}
    cout = 0
    trouve = None

    def ajouter(t, prog, vec):
        nonlocal trouve
        typ = _type(vec)
        if typ is None or (typ, vec) in vus:
            return
        vus.add((typ, vec))
        if typ == "n":
            index_n[vec] = (t, prog)
        banques.setdefault(t, {"n": [], "b": [], "l": []})[typ].append((prog, vec))
        if typ == typ_cible and vec == cible:
            trouve = prog

    for i in range(arite):
        ajouter(1, ("arg", i), tuple(norm(x[i]) for x in xs))
        if trouve:
            return {"programme": trouve, "cout": cout}
    for c in constantes:
        ajouter(1, ("cst", c), (c,) * m)
    if trouve:
        return {"programme": trouve, "cout": cout}

    operations = [(nom, sig[0], sig[1], sig[3], sig[2]) for nom, sig in OPS.items() if nom not in interdits]
    for nom, (k, ret) in (signatures or {}).items():
        operations.append((nom, "n" * k, ret, False, ("appel", nom)))
    operations.sort(key=lambda o: len(o[1]))  # opérations à un argument d'abord : peu coûteuses

    def masque(vec):
        return sum(1 << i for i, v in enumerate(vec) if v)

    def combiner_booleens(limite=3000):
        """Décomposition : cible = P et Q (P, Q vrais partout où la cible l'est) ou P ou Q (P, Q inclus dans la cible)."""
        nonlocal cout
        T = masque(cible)
        tout = (1 << m) - 1
        items = sorted(((sz, prog, masque(vec)) for sz, b in banques.items() for prog, vec in b["b"]), key=lambda x: x[0])[:limite]
        sur = [(sz, p_, k) for sz, p_, k in items if k & T == T and k != T]
        sous = [(sz, p_, k) for sz, p_, k in items if k & ~T & tout == 0 and k != T and k]
        meilleur = None
        for groupe, op, test in ((sur, "et", lambda a, b: a & b == T), (sous, "ou", lambda a, b: a | b == T)):
            for i, (s1, p1, k1) in enumerate(groupe):
                if meilleur and s1 >= meilleur[0]:
                    break
                for s2, p2, k2 in groupe[i + 1:]:
                    cout += 1
                    if meilleur and s1 + s2 + 1 >= meilleur[0]:
                        break
                    if test(k1, k2):
                        meilleur = (s1 + s2 + 1, (op, p1, p2))
                        break
        return meilleur[1] if meilleur else None

    lieurs = {}
    inversibles = [o for o in ("add", "sub", "mul", "div") if o not in interdits]

    def inverser(t):
        """Rencontre au milieu : cible = op(A, B) ; pour chaque A connu, la valeur requise de B se calcule
        (B = c - A, A - c, c + A, c / A, A / c, c * A) et se cherche dans l'index des vecteurs déjà construits.
        Trouve des programmes de taille t sans énumérer toutes les paires."""
        nonlocal cout
        if typ_cible != "n" or not inversibles:
            return None
        c = cible
        c_non_nul = all(v != 0 for v in c)
        for sa in range(1, (t - 1) // 2 + 1):  # on parcourt le plus petit côté, l'autre se lit dans l'index
            sb = t - 1 - sa
            for prog_a, a in banques.get(sa, {}).get("n", []):
                cout += 2
                a_non_nul = all(v != 0 for v in a)
                essais = []
                if "add" in inversibles:
                    essais.append(("add", True, tuple(norm(x - y) for x, y in zip(c, a))))
                if "sub" in inversibles:
                    essais.append(("sub", True, tuple(norm(y - x) for x, y in zip(c, a))))   # A - B = c
                    essais.append(("sub", False, tuple(norm(x + y) for x, y in zip(c, a))))  # B - A = c
                if "mul" in inversibles and a_non_nul:
                    essais.append(("mul", True, tuple(norm(Fraction(x) / y) for x, y in zip(c, a))))
                if "div" in inversibles:
                    if c_non_nul and all(y != 0 for y in a):
                        essais.append(("div", True, tuple(norm(Fraction(y) / x) for x, y in zip(c, a))))  # A / B = c
                    if a_non_nul:
                        essais.append(("div", False, tuple(norm(x * y) for x, y in zip(c, a))))  # B / A = c
                for op, a_gauche, besoin in essais:
                    hit = index_n.get(besoin)
                    if hit and hit[0] <= sb:
                        return (op, prog_a, hit[1]) if a_gauche else (op, hit[1], prog_a)
        return None

    def besoins(c, a):
        """(op, A à gauche ?, vecteur requis pour l'autre opérande) tels que op(A, B) = c ou op(B, A) = c."""
        out = []
        c_nn = all(v != 0 for v in c)
        a_nn = all(v != 0 for v in a)
        try:
            if "add" in inversibles:
                out.append(("add", True, tuple(norm(x - y) for x, y in zip(c, a))))
            if "sub" in inversibles:
                out.append(("sub", True, tuple(norm(y - x) for x, y in zip(c, a))))
                out.append(("sub", False, tuple(norm(x + y) for x, y in zip(c, a))))
            if "mul" in inversibles and a_nn:
                out.append(("mul", True, tuple(norm(Fraction(x) / y) for x, y in zip(c, a))))
            if "div" in inversibles:
                if c_nn and a_nn:
                    out.append(("div", True, tuple(norm(Fraction(y) / x) for x, y in zip(c, a))))
                if a_nn:
                    out.append(("div", False, tuple(norm(x * y) for x, y in zip(c, a))))
        except (TypeError, ZeroDivisionError):
            pass
        return out

    def descendre(c, prof, petits, vus_b):
        """Décomposition descendante (fonctions témoins) : c = op(A, B) avec A petit ; B lu dans l'index ou
        décomposé à son tour. Trouve par exemple (mul h (div (add a b) 2)) sans énumérer la taille 7."""
        nonlocal cout
        for prog_a, a in petits:
            for op, gauche, b in besoins(c, a):
                cout += 1
                hit = index_n.get(b)
                if hit:
                    return (op, prog_a, hit[1]) if gauche else (op, hit[1], prog_a)
                if prof > 1 and b not in vus_b:
                    vus_b.add(b)
                    sous = descendre(b, prof - 1, petits[:40], vus_b)
                    if sous is not None:
                        return (op, prog_a, sous) if gauche else (op, sous, prog_a)
        return None

    for t in range(2, taille_max + 1):
        if t in (4, 5) and typ_cible == "n" and inversibles:
            petits = [x for sz in (1, 2) for x in banques.get(sz, {}).get("n", [])]
            prog_d = descendre(cible, 2, petits, set())
            if prog_d is not None:
                return {"programme": prog_d, "cout": cout}
        if t >= 3:
            prog_i = inverser(t)
            if prog_i is not None:
                return {"programme": prog_i, "cout": cout}
        if t == 4 and arite >= 1:  # boucles seulement si rien de plus simple n'a suffi
            cands, c_l = candidats_lieurs(xs, arite, budget // 4)
            cout += c_l
            for tl, prog, vec in cands:
                lieurs.setdefault(tl, []).append((prog, vec))
        for prog_l, vec_l in lieurs.get(t, []):
            ajouter(t, prog_l, vec_l)
            if trouve:
                return {"programme": trouve, "cout": cout}
        if typ_cible == "b" and t >= 4:
            prog = combiner_booleens()
            if prog is not None:
                return {"programme": prog, "cout": cout}
        for nom, types, ret, commut, f in operations:
            r = len(types)
            for parts in _partitions(t - 1, r):
                if commut and r == 2 and parts[0] > parts[1]:
                    continue
                listes = []
                for p, ty in zip(parts, types):
                    listes.append(banques.get(p, {}).get(ty, []))
                if not all(listes):
                    continue
                meme = commut and r == 2 and parts[0] == parts[1]
                for idx, combo in enumerate(product(*[range(len(l)) for l in listes])):
                    if meme and combo[0] > combo[1]:
                        continue
                    enfants = [listes[j][combo[j]] for j in range(r)]
                    cout += m
                    if cout > budget:
                        return {"programme": None, "cout": cout}
                    vec = []
                    try:
                        for e in range(m):
                            vals = [c[1][e] for c in enfants]
                            if nom == "si":
                                v = vals[1] if vals[0] is True else (vals[2] if vals[0] is False else None)
                                if v is None or isinstance(v, bool):
                                    raise Erreur("si")
                            elif isinstance(f, tuple):
                                v = evaluer(biblio[nom], tuple(vals), biblio)
                            else:
                                v = norm(f(*vals))
                            vec.append(v)
                    except ERREURS:
                        continue
                    prog = (f + tuple(c[0] for c in enfants)) if isinstance(f, tuple) else (nom,) + tuple(c[0] for c in enfants)
                    ajouter(t, prog, tuple(vec))
                    if trouve:
                        return {"programme": trouve, "cout": cout}
    return {"programme": None, "cout": cout}


def _egal(a, b):
    if type(a) is bool or type(b) is bool:
        return type(a) is bool and type(b) is bool and a == b
    if isinstance(a, tuple) or isinstance(b, tuple):
        return isinstance(a, tuple) and isinstance(b, tuple) and a == b
    return a == b


def echecs(prog, exemples, biblio=None):
    mauvais = []
    for a, y in exemples:
        try:
            ok = _egal(evaluer(prog, tuple(a), biblio), norm(y))
        except ERREURS:
            ok = False
        if not ok:
            mauvais.append((a, y))
    return mauvais
