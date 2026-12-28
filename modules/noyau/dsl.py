"""Langage de calcul exact de Mira.

Valeurs : entiers Python, rationnels (Fraction) ou booléens. Aucun flottant, aucun accès système.
Un programme est un arbre : ('arg', i) | ('cst', v) | (op, enfant, ...) | ('appel', nom, enfant, ...).
Les compétences apprises deviennent des opérations 'appel' réutilisables (bibliothèque).
"""
from fractions import Fraction
import math, re

LIM_BITS = 4096


class Erreur(Exception):
    """Calcul hors domaine : le candidat est simplement écarté."""


MAX_LISTE = 2000


def norm(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (tuple, list)):
        if len(v) > MAX_LISTE:
            raise Erreur("liste trop longue")
        return tuple(norm(x) for x in v)
    if isinstance(v, Fraction):
        if v.denominator == 1:
            v = int(v.numerator)
        else:
            if abs(v.numerator).bit_length() > LIM_BITS or v.denominator.bit_length() > LIM_BITS:
                raise Erreur("trop grand")
            return v
    if isinstance(v, int):
        if v.bit_length() > LIM_BITS:
            raise Erreur("trop grand")
        return v
    raise Erreur("type")


def _ent(v):
    if isinstance(v, (bool, tuple)) or not isinstance(v, int):
        raise Erreur("entier attendu")
    return v


def _num(v):
    if isinstance(v, (bool, tuple)):
        raise Erreur("nombre attendu")
    return v


def _liste(v):
    if not isinstance(v, tuple):
        raise Erreur("liste attendue")
    return v


def _elem(l, k):
    l, k = _liste(l), _ent(k)
    if not 1 <= k <= len(l):
        raise Erreur("indice hors liste")
    return l[k - 1]


def _non_vide(l):
    if not _liste(l):
        raise Erreur("liste vide")
    return l


def _bool(v):
    if not isinstance(v, bool):
        raise Erreur("booléen attendu")
    return v


def _div(a, b):
    a, b = _num(a), _num(b)
    if b == 0:
        raise Erreur("division par zéro")
    return Fraction(a) / b


def _quo(a, b):
    a, b = _ent(a), _ent(b)
    if b == 0:
        raise Erreur("division par zéro")
    return a // b


def _mod(a, b):
    a, b = _ent(a), _ent(b)
    if b == 0:
        raise Erreur("modulo zéro")
    return a % b


def _puis(a, e):
    a, e = _num(a), _ent(e)
    if abs(e) > 512:
        raise Erreur("exposant")
    taille = (abs(a).numerator.bit_length() + (a.denominator.bit_length() if isinstance(a, Fraction) else 0)) if a else 0
    if taille * abs(e) > LIM_BITS:
        raise Erreur("trop grand")
    if e < 0 and a == 0:
        raise Erreur("zéro négatif")
    return Fraction(a) ** e if e < 0 else a ** e


def _pgcd(a, b):
    return math.gcd(_ent(a), _ent(b))


def _ppcm(a, b):
    a, b = _ent(a), _ent(b)
    return abs(a * b) // math.gcd(a, b) if a and b else 0


def _comb(n, k):
    n, k = _ent(n), _ent(k)
    if n < 0 or n > 2000:
        raise Erreur("domaine")
    return math.comb(n, k) if 0 <= k <= n else 0


def _perm(n, k):
    n, k = _ent(n), _ent(k)
    if n < 0 or n > 2000:
        raise Erreur("domaine")
    return math.perm(n, k) if 0 <= k <= n else 0


def _fact(n):
    n = _ent(n)
    if not 0 <= n <= 300:
        raise Erreur("domaine")
    return math.factorial(n)


def _racine(a):
    a = _num(a)
    if a < 0:
        raise Erreur("négatif")
    f = Fraction(a)
    p, q = math.isqrt(f.numerator), math.isqrt(f.denominator)
    if p * p != f.numerator or q * q != f.denominator:
        raise Erreur("racine non exacte")
    return Fraction(p, q)


def _premier(n):
    n = _ent(n)
    if n < 2:
        return False
    if n > 10 ** 12:
        raise Erreur("domaine")
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17):
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _facteurs(n):
    n = _ent(n)
    if not 1 <= n <= 10 ** 10:
        raise Erreur("domaine")
    f, p = {}, 2
    while p * p <= n:
        while n % p == 0:
            f[p] = f.get(p, 0) + 1
            n //= p
        p += 1 if p == 2 else 2
    if n > 1:
        f[n] = f.get(n, 0) + 1
    return f


def _ndiv(n):
    return math.prod(e + 1 for e in _facteurs(n).values())


def _sdiv(n):
    return math.prod((p ** (e + 1) - 1) // (p - 1) for p, e in _facteurs(n).items())


def _phi(n):
    r = _ent(n)
    for p in _facteurs(n):
        r = r // p * (p - 1)
    return r


def _fib(n):
    n = _ent(n)
    if not 0 <= n <= 1000:
        raise Erreur("domaine")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _chiffres(n):
    n = _ent(n)
    if n < 0:
        raise Erreur("négatif")
    return sum(int(c) for c in str(n))


def _divise(a, b):
    a, b = _ent(a), _ent(b)
    if a == 0:
        raise Erreur("zéro")
    return b % a == 0


def _puismod(a, e, n):
    a, e, n = _ent(a), _ent(e), _ent(n)
    if n <= 0 or e < 0 or e > 10 ** 18:
        raise Erreur("domaine")
    return pow(a, e, n)


def _invmod(a, n):
    a, n = _ent(a), _ent(n)
    if n <= 1:
        raise Erreur("domaine")
    try:
        return pow(a, -1, n)
    except ValueError:
        raise Erreur("non inversible")


def _nchiffres(n):
    n = _ent(n)
    return len(str(abs(n)))


# nom -> (types des arguments, type du résultat, fonction, commutative)
# 'n' : nombre, 'b' : booléen
OPS = {
    "add": ("nn", "n", lambda a, b: _num(a) + _num(b), True),
    "sub": ("nn", "n", lambda a, b: _num(a) - _num(b), False),
    "mul": ("nn", "n", lambda a, b: _num(a) * _num(b), True),
    "div": ("nn", "n", _div, False),
    "quo": ("nn", "n", _quo, False),
    "mod": ("nn", "n", _mod, False),
    "puis": ("nn", "n", _puis, False),
    "pgcd": ("nn", "n", _pgcd, True),
    "ppcm": ("nn", "n", _ppcm, True),
    "comb": ("nn", "n", _comb, False),
    "perm": ("nn", "n", _perm, False),
    "min": ("nn", "n", lambda a, b: min(_num(a), _num(b)), True),
    "max": ("nn", "n", lambda a, b: max(_num(a), _num(b)), True),
    "neg": ("n", "n", lambda a: -_num(a), False),
    "abs": ("n", "n", lambda a: abs(_num(a)), False),
    "carre": ("n", "n", lambda a: _num(a) * a, False),
    "fact": ("n", "n", _fact, False),
    "racine": ("n", "n", _racine, False),
    "plancher": ("n", "n", lambda a: math.floor(_num(a)), False),
    "plafond": ("n", "n", lambda a: math.ceil(_num(a)), False),
    "ndiv": ("n", "n", _ndiv, False),
    "sdiv": ("n", "n", _sdiv, False),
    "phi": ("n", "n", _phi, False),
    "fib": ("n", "n", _fib, False),
    "chiffres": ("n", "n", _chiffres, False),
    "premier": ("n", "b", _premier, False),
    "pair": ("n", "b", lambda a: _ent(a) % 2 == 0, False),
    "egal": ("nn", "b", lambda a, b: _num(a) == _num(b), True),
    "inf": ("nn", "b", lambda a, b: _num(a) < _num(b), False),
    "infeg": ("nn", "b", lambda a, b: _num(a) <= _num(b), False),
    "divise": ("nn", "b", _divise, False),
    "puismod": ("nnn", "n", _puismod, False),
    "invmod": ("nn", "n", _invmod, False),
    "nchiffres": ("n", "n", _nchiffres, False),
    "lg": ("l", "n", lambda l: len(_liste(l)), False),
    "somme_l": ("l", "n", lambda l: sum(_num(x) for x in _liste(l)), False),
    "max_l": ("l", "n", lambda l: max(_non_vide(l)), False),
    "min_l": ("l", "n", lambda l: min(_non_vide(l)), False),
    "trier": ("l", "l", lambda l: tuple(sorted(_liste(l))), False),
    "inverser": ("l", "l", lambda l: _liste(l)[::-1], False),
    "elem": ("ln", "n", _elem, False),
    "distincts": ("l", "l", lambda l: tuple(dict.fromkeys(_liste(l))), False),
    "concat": ("ll", "l", lambda a, b: _liste(a) + _liste(b), False),
    "et": ("bb", "b", lambda a, b: _bool(a) and _bool(b), True),
    "ou": ("bb", "b", lambda a, b: _bool(a) or _bool(b), True),
    "non": ("b", "b", lambda a: not _bool(a), False),
    "si": ("bnn", "n", None, False),
}


LIEURS = {"somme": "i", "produit": "i", "compte": "i", "iterer": "x"}
LIEURS_LISTE = {"carte": "x", "filtre": "x", "compte_si": "x"}
MAX_ITER = 5000


def evaluer(prog, args, biblio=None, prof=0, var=None):
    if prof > 40:
        raise Erreur("profondeur")
    t = prog[0]
    if t == "var":
        if var is None:
            raise Erreur("variable liée hors de portée")
        return var
    if t in LIEURS_LISTE:
        l = _liste(evaluer(prog[2], args, biblio, prof + 1, var))
        sortie = []
        for x in l:
            v = evaluer(prog[1], args, biblio, prof + 1, x)
            if t == "carte":
                sortie.append(_num(v))
            elif _bool(v):
                sortie.append(x)
        return len(sortie) if t == "compte_si" else norm(tuple(sortie))
    if t in LIEURS:
        corps = prog[1]
        a = evaluer(prog[2], args, biblio, prof + 1, var)
        b = evaluer(prog[3], args, biblio, prof + 1, var)
        if t == "iterer":
            n = _ent(b)
            if not 0 <= n <= MAX_ITER:
                raise Erreur("itérations")
            x = a
            for _ in range(n):
                x = evaluer(corps, args, biblio, prof + 1, x)
            return x
        lo, hi = _ent(a), _ent(b)
        if hi - lo > MAX_ITER:
            raise Erreur("intervalle trop grand")
        acc = 0 if t != "produit" else 1
        for i in range(lo, hi + 1):
            v = evaluer(corps, args, biblio, prof + 1, i)
            if t == "somme":
                acc = norm(acc + _num(v))
            elif t == "produit":
                acc = norm(acc * _num(v))
            else:
                acc += 1 if _bool(v) else 0
        return acc
    if t == "arg":
        return args[prog[1]]
    if t == "cst":
        return prog[1]
    if t == "appel":
        if not biblio or prog[1] not in biblio:
            raise Erreur("compétence inconnue")
        sous = tuple(evaluer(e, args, biblio, prof + 1, var) for e in prog[2:])
        return evaluer(biblio[prog[1]], sous, biblio, prof + 1)
    if t == "si":
        c = _bool(evaluer(prog[1], args, biblio, prof + 1, var))
        return evaluer(prog[2] if c else prog[3], args, biblio, prof + 1, var)
    if t not in OPS:
        raise Erreur("opération inconnue")
    vals = [evaluer(e, args, biblio, prof + 1, var) for e in prog[1:]]
    try:
        return norm(OPS[t][2](*vals))
    except (ZeroDivisionError, OverflowError, ValueError) as e:
        raise Erreur(str(e))


def taille(prog):
    if prog[0] in ("arg", "cst", "var"):
        return 1
    debut = 2 if prog[0] == "appel" else 1
    return 1 + sum(taille(e) for e in prog[debut:])


def valeur_texte(v):
    if isinstance(v, tuple):
        return "[" + ", ".join(valeur_texte(x) for x in v) + "]"
    if isinstance(v, bool):
        return "oui" if v else "non"
    if isinstance(v, Fraction):
        return f"{v.numerator}/{v.denominator}"
    return str(v)


def lire_valeur(s):
    """Lit une réponse exacte : entier, p/q, décimal à virgule ou point, oui/non, true/false."""
    if isinstance(s, bool):
        return s
    if isinstance(s, (list, tuple)):
        return norm(tuple(lire_valeur(x) for x in s))
    if isinstance(s, int):
        return norm(s)
    if isinstance(s, float):
        if s.is_integer():
            return int(s)
        raise Erreur("flottant non exact")
    s = str(s).strip().lower()
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return tuple() if not inner else norm(tuple(lire_valeur(x) for x in re.split(r"\s*[;,]\s+|\s*;\s*|,(?=\s*-?\d)", inner)))
    if s in ("oui", "vrai", "true", "yes"):
        return True
    if s in ("non", "faux", "false", "no"):
        return False
    s = s.replace(" ", "").replace(",", ".")
    if re.fullmatch(r"-?\d+(/\d+)?", s) or re.fullmatch(r"-?\d+\.\d+", s):
        return norm(Fraction(s))
    raise Erreur(f"valeur illisible : {s[:40]}")


# --- texte des programmes (expressions parenthésées) -----------------------------------------

def en_texte(prog, noms=None):
    t = prog[0]
    if t == "var":
        return "i"
    if t in LIEURS_LISTE:
        corps = re.sub(r"(?<![\w])i(?![\w])", "x", en_texte(prog[1], noms))
        return f"({t} {corps} {en_texte(prog[2], noms)})"
    if t in LIEURS:
        corps = en_texte(prog[1], noms)
        if t == "iterer":
            corps = re.sub(r"(?<![\w])i(?![\w])", "x", corps)
        return f"({t} {corps} {en_texte(prog[2], noms)} {en_texte(prog[3], noms)})"
    if t == "arg":
        return noms[prog[1]] if noms else f"a{prog[1]}"
    if t == "cst":
        return valeur_texte(prog[1]) if not isinstance(prog[1], bool) else ("vrai" if prog[1] else "faux")
    if t == "appel":
        return "(" + " ".join([prog[1]] + [en_texte(e, noms) for e in prog[2:]]) + ")"
    return "(" + " ".join([t] + [en_texte(e, noms) for e in prog[1:]]) + ")"


def lire(texte, noms, biblio=()):
    """Lit une expression parenthésée ; les noms d'emplacements deviennent des arguments."""
    jetons = re.findall(r"\(|\)|[^\s()]+", texte)
    pos = 0

    def un():
        nonlocal pos
        if pos >= len(jetons):
            raise Erreur("expression incomplète")
        j = jetons[pos]
        pos += 1
        if j == "(":
            op = jetons[pos]
            pos += 1
            enfants = []
            while pos < len(jetons) and jetons[pos] != ")":
                enfants.append(un())
            if pos >= len(jetons):
                raise Erreur("parenthèse manquante")
            pos += 1
            if op in LIEURS_LISTE:
                if len(enfants) != 2:
                    raise Erreur(f"{op} attend (corps liste)")
                return (op, *enfants)
            if op in LIEURS:
                if len(enfants) != 3:
                    raise Erreur(f"{op} attend (corps début fin)")
                return (op, *enfants)
            if op in OPS:
                attendu = len(OPS[op][0])
                if len(enfants) != attendu:
                    raise Erreur(f"{op} attend {attendu} arguments")
                return (op, *enfants)
            if op in biblio:
                return ("appel", op, *enfants)
            raise Erreur(f"opération inconnue : {op}")
        if j == ")":
            raise Erreur("parenthèse en trop")
        if j in noms:
            return ("arg", noms.index(j))
        if j in ("i", "x"):
            return ("var",)
        if j in ("vrai", "faux"):
            return ("cst", j == "vrai")
        return ("cst", lire_valeur(j))

    prog = un()
    if pos != len(jetons):
        raise Erreur("texte en trop")
    return prog


# --- traduction en Python (domaine programmation) --------------------------------------------
# Chaque opération garde EXACTEMENT sa sémantique ci-dessus ; celles qui ne s'écrivent pas en une expression simple
# passent par une petite fonction auxiliaire, émise seulement si elle sert. La traduction est vérifiée à l'exécution
# (programmation.verifier_python) sur des cas jamais vus avant d'être donnée.
AIDES_PY = {
    "puissance": "def puissance(a, e):\n    return Fraction(a) ** e if e < 0 else a ** e",
    "combinaisons": "def combinaisons(n, k):\n    return math.comb(n, k) if 0 <= k <= n else 0",
    "arrangements": "def arrangements(n, k):\n    return math.perm(n, k) if 0 <= k <= n else 0",
    "racine_exacte": ("def racine_exacte(a):\n    f = Fraction(a)\n    p, q = math.isqrt(f.numerator), math.isqrt(f.denominator)\n"
                      "    if p * p != f.numerator or q * q != f.denominator:\n        raise ValueError(\"racine non exacte\")\n"
                      "    return Fraction(p, q)"),
    "facteurs": ("def facteurs(n):\n    f, p = {}, 2\n    while p * p <= n:\n        while n % p == 0:\n"
                 "            f[p] = f.get(p, 0) + 1\n            n //= p\n        p += 1 if p == 2 else 2\n"
                 "    if n > 1:\n        f[n] = f.get(n, 0) + 1\n    return f"),
    "nb_diviseurs": "def nb_diviseurs(n):\n    return math.prod(e + 1 for e in facteurs(n).values())",
    "somme_diviseurs": "def somme_diviseurs(n):\n    return math.prod((p ** (e + 1) - 1) // (p - 1) for p, e in facteurs(n).items())",
    "indicatrice": "def indicatrice(n):\n    r = n\n    for p in facteurs(n):\n        r = r // p * (p - 1)\n    return r",
    "fibonacci": "def fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a",
    "est_premier": ("def est_premier(n):\n    if n < 2:\n        return False\n    d = 2\n    while d * d <= n:\n"
                    "        if n % d == 0:\n            return False\n        d += 1\n    return True"),
}
DEPEND_PY = {"nb_diviseurs": ("facteurs",), "somme_diviseurs": ("facteurs",), "indicatrice": ("facteurs",)}
OPS_PY = {
    "add": "({0} + {1})", "sub": "({0} - {1})", "mul": "({0} * {1})", "div": "(Fraction({0}) / {1})",
    "quo": "({0} // {1})", "mod": "({0} % {1})", "puis": "puissance({0}, {1})", "pgcd": "math.gcd({0}, {1})",
    "ppcm": "math.lcm({0}, {1})", "comb": "combinaisons({0}, {1})", "perm": "arrangements({0}, {1})",
    "min": "min({0}, {1})", "max": "max({0}, {1})", "neg": "(-{0})", "abs": "abs({0})", "carre": "({0} ** 2)",
    "fact": "math.factorial({0})", "racine": "racine_exacte({0})", "plancher": "math.floor({0})",
    "plafond": "math.ceil({0})", "ndiv": "nb_diviseurs({0})", "sdiv": "somme_diviseurs({0})", "phi": "indicatrice({0})",
    "fib": "fibonacci({0})", "chiffres": "sum(int(c) for c in str({0}))", "premier": "est_premier({0})",
    "pair": "({0} % 2 == 0)", "egal": "({0} == {1})", "inf": "({0} < {1})", "infeg": "({0} <= {1})",
    "divise": "({1} % {0} == 0)", "puismod": "pow({0}, {1}, {2})", "invmod": "pow({0}, -1, {1})",
    "nchiffres": "len(str(abs({0})))", "lg": "len({0})", "somme_l": "sum({0})", "max_l": "max({0})",
    "min_l": "min({0})", "trier": "sorted({0})", "inverser": "list(reversed({0}))", "elem": "{0}[{1} - 1]",
    "distincts": "list(dict.fromkeys({0}))", "concat": "(list({0}) + list({1}))", "et": "({0} and {1})",
    "ou": "({0} or {1})", "non": "(not {0})", "si": "({1} if {0} else {2})",
}


def _cst_py(v):
    if isinstance(v, bool):
        return repr(v)
    if isinstance(v, tuple):
        return "[" + ", ".join(_cst_py(x) for x in v) + "]"
    if isinstance(v, Fraction):
        return f"Fraction({v.numerator}, {v.denominator})"
    return repr(v)


NOMS_LIES = {"x": ("x", "y", "z"), "i": ("i", "j", "k")}


def _lie(base, n):
    noms = NOMS_LIES[base]
    return noms[n] if n < len(noms) else f"{base}{n}"


def _nu(e):
    """Retire une paire de parenthèses extérieures quand elle entoure toute l'expression (argument seul d'un appel,
    expression renvoyée) : « sorted(xs + ys) » plutôt que « sorted((xs + ys)) »."""
    if not (e.startswith("(") and e.endswith(")")):
        return e
    prof = 0
    for k, c in enumerate(e):
        prof += c == "("
        prof -= c == ")"
        if prof == 0 and k < len(e) - 1:
            return e  # « (a) + (b) » : les parenthèses ne vont pas ensemble
    return e[1:-1]


def _expr_py(prog, noms, aides, appels, var=None, n=0):
    """n : nombre de lieurs englobants (variables nommées x, y, z ou i, j, k, comme on l'écrirait)."""
    t = prog[0]
    if t == "var":
        if var is None:
            raise Erreur("variable liée hors de portée")
        return var
    if t == "arg":
        return noms[prog[1]]
    if t == "cst":
        return _cst_py(prog[1])
    if t in LIEURS_LISTE:
        v = _lie("x", n)
        corps = _expr_py(prog[1], noms, aides, appels, v, n + 1)
        l = _expr_py(prog[2], noms, aides, appels, var, n)
        return {"carte": f"[{corps} for {v} in {l}]", "filtre": f"[{v} for {v} in {l} if {corps}]",
                "compte_si": f"sum(1 for {v} in {l} if {corps})"}[t]
    if t in LIEURS:
        v = _lie("x" if t == "iterer" else "i", n)
        corps = _expr_py(prog[1], noms, aides, appels, v, n + 1)
        a = _expr_py(prog[2], noms, aides, appels, var, n)
        b = _expr_py(prog[3], noms, aides, appels, var, n)
        if t == "iterer":
            return f"functools.reduce(lambda {v}, _: {corps}, range({b}), {a})"
        bornes = f"range({a}, {b} + 1)"
        return {"somme": f"sum({corps} for {v} in {bornes})", "produit": f"math.prod({corps} for {v} in {bornes})",
                "compte": f"sum(1 for {v} in {bornes} if {corps})"}[t]
    if t == "appel":
        appels.add(prog[1])
        return f"{prog[1]}(" + ", ".join(_expr_py(e, noms, aides, appels, var, n) for e in prog[2:]) + ")"
    if t not in OPS_PY:
        raise Erreur(f"opération sans traduction : {t}")
    gabarit = OPS_PY[t]
    m = re.match(r"(\w+)\(", gabarit)
    if m and m.group(1) in AIDES_PY:
        aides.add(m.group(1))
        aides.update(DEPEND_PY.get(m.group(1), ()))
    args = [_expr_py(e, noms, aides, appels, var, n) for e in prog[1:]]
    if len(args) == 1 and re.fullmatch(r"[\w.]+\(\{0\}\)", gabarit):  # appel à un seul argument
        args = [_nu(args[0])]
    return gabarit.format(*args)


def arite(prog):
    """Nombre d'arguments d'un programme : un de plus que le plus grand indice d'argument employé."""
    if prog[0] == "arg":
        return prog[1] + 1
    if prog[0] in ("cst", "var"):
        return 0
    return max([arite(e) for e in prog[(2 if prog[0] == "appel" else 1):] if isinstance(e, tuple)] or [0])


def en_python(prog, noms, nom="solution", description="", biblio=None, biblio_noms=None):
    """Programme du langage -> module Python autonome (une fonction `nom(noms…)`, ses auxiliaires et les compétences
    appelées). biblio : {compétence: arbre} ; biblio_noms : {compétence: noms de ses paramètres}."""
    aides, appels, defs = set(), set(), []
    corps = _expr_py(prog, noms, aides, appels)
    faites, pile = set(), sorted(appels)
    while pile:
        k = pile.pop()
        if k in faites:
            continue
        if not biblio or k not in biblio:
            raise Erreur(f"compétence inconnue : {k}")
        faites.add(k)
        ns = (biblio_noms or {}).get(k) or [f"a{i}" for i in range(arite(biblio[k]))]
        sous = set()
        defs.append(f"def {k}({', '.join(ns)}):\n    return {_nu(_expr_py(biblio[k], ns, aides, sous))}")
        pile += sorted(sous - faites)
    description = description.replace('"' * 3, "'" * 3).strip()
    principal = (f"def {nom}({', '.join(noms)}):\n" + (f'    """{description}"""\n' if description else "")
                 + f"    return {_nu(corps)}")
    blocs = [AIDES_PY[a] for a in sorted(aides)] + defs + [principal]
    entete = [f"import {m}" for m in ("functools", "math") if any(re.search(rf"\b{m}\.", b) for b in blocs)]
    if any("Fraction(" in b for b in blocs):
        entete.append("from fractions import Fraction")
    return "\n\n\n".join((["\n".join(entete)] if entete else []) + blocs) + "\n"
