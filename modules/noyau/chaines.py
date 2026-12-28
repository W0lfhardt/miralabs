"""Prototype (jalon 1 de l'apprentissage ouvert) : induction de transformations de chaînes à partir
d'exemples d'entrées/sorties SEULS — aucun générateur, aucun oracle, aucun indice écrits par un professeur.

Pourquoi ce domaine : il est aujourd'hui hors de portée par construction. Le langage de Mira (dsl.py)
rejette les chaînes (norm lève « type ») et les consignes du professeur l'interdisent (« Jamais de
flottant ni de chaîne », cours.py). Aucune famille de chaînes n'existe dans le dépôt.

La voie générique minimale, fidèle aux recettes en service (synthese.py, apprendre.induire) :
- un petit langage de BRIQUES de chaînes (arbre-tuple, comme le DSL) : extraction par séparateur,
  casse, inversion, remplacement, concaténation, constantes lues dans les exemples ;
- synthèse ascendante du plus petit programme cohérent, avec équivalence observationnelle
  (même biais d'Occam et même comptage du coût que synthese.synthetiser : chaque candidat essayé
  coûte autant d'évaluations qu'il y a d'exemples) ;
- boucle par contre-exemples (CEGIS) : le candidat est vérifié sur des cas neufs du réservoir
  d'apprentissage, le premier contre-exemple rejoint les exemples ;
- porte de validation sur des cas tenus à part, JAMAIS réinjectés : 100 % exigé, sinon ABSTENTION
  motivée. C'est l'équivalent, pour ce prototype, du niveau « recoupé » et des examens scellés :
  ce qui sert à décider ne sert pas à apprendre.

Jalon 2 : budget d'abstention adaptatif — prouver « impossible » coûtait 27 M d'évaluations et
45 synthèses pleines (66-77 s) contre ≤ 1 s pour apprendre. Désormais : fermeture de la banque
détectée dans la synthèse (espace « épuisé » = preuve, sans relance), budget par synthèse divisé
par deux à chaque échec sans progrès du langage (empreinte des variantes/littéraux), budget
total d'induction, et coût de chaque issue journalisé via le paramètre « journal » d'induire.

Jalon 2, deuxième volet : lieur sur les mots — la brique « par_mots » applique un programme-mot
à chaque mot de la chaîne (mots séparés par des espaces) et recolle les résultats par une
jointure lue dans les exemples. C'est le lieur qui manquait pour les initiales et la casse par
mot, restées en abstention au jalon 1. Le programme-mot est un programme du même langage,
énuméré depuis les banques de tailles inférieures ; pas d'imbrication de par_mots dans un
programme-mot (aucun usage mesuré). La jointure, comme les séparateurs de « morceau », est un
paramètre lu dans les exemples : elle ne compte pas comme un nœud dans la taille.

Limites assumées : une seule entrée (une chaîne), pas de lieur sur les caractères, pas de
sortie numérique. Voir l'étude mira-apprentissage-ouvert.md.

Jalon 3 : ce langage est désormais le moteur d’un domaine inscrit au registre
(chaines_domaine.py : reconnaissance par la forme, réponse, mémoire propre ;
examen_chaines.py : épreuve scellée du domaine).
"""
import re

MAX_LONG = 400
MAX_BANQUE = 2500


class ErreurChaine(Exception):
    """Transformation hors domaine sur cette entrée : le candidat est simplement écarté."""


class _Budget(Exception):
    """Budget d'évaluations épuisé : on dénoue immédiatement (les boucles d'énumération sont larges)."""


SEPARATEURS = (" ", "@", ".", "-", "_", "/", "'")
VOYELLES = "aeiouyAEIOUY"
REMPLACE_VERS = ("", " ", "-", "_")


def _chaine(v):
    if not isinstance(v, str) or len(v) > MAX_LONG:
        raise ErreurChaine("chaîne trop longue ou mauvais type")
    return v


def evaluer(prog, s, prof=0):
    """Évalue un programme-brique sur la chaîne s. Lève ErreurChaine si hors domaine."""
    if prof > 30:
        raise ErreurChaine("profondeur")
    t = prog[0]
    if t == "arg":
        return s
    if t == "cst":
        return prog[1]
    if t == "concat":
        return _chaine(evaluer(prog[1], s, prof + 1) + evaluer(prog[2], s, prof + 1))
    if t == "par_mots":
        v = _chaine(evaluer(prog[1], s, prof + 1))
        return _chaine(prog[3].join(_chaine(evaluer(prog[2], mot, prof + 1))
                                     for mot in v.split(" ")))
    v = _chaine(evaluer(prog[1], s, prof + 1))
    if t == "maj":
        return v.upper()
    if t == "min":
        return v.lower()
    if t == "cap":
        return v[:1].upper() + v[1:].lower() if v else v
    if t == "inv":
        return v[::-1]
    if t == "trim":
        return v.strip()
    if t == "morceau":
        sep, k = prog[2], prog[3]
        if sep not in v:
            raise ErreurChaine("séparateur absent")
        morceaux = v.split(sep)
        i = k - 1 if k > 0 else len(morceaux) + k
        if not 0 <= i < len(morceaux):
            raise ErreurChaine("morceau hors limites")
        return morceaux[i]
    if t == "avant":
        if prog[2] not in v:
            raise ErreurChaine("séparateur absent")
        return v.split(prog[2], 1)[0]
    if t == "apres":
        if prog[2] not in v:
            raise ErreurChaine("séparateur absent")
        return v.split(prog[2], 1)[1]
    if t == "prefixe":
        if len(v) < prog[2]:
            raise ErreurChaine("chaîne trop courte")
        return v[:prog[2]]
    if t == "suffixe":
        if len(v) < prog[2]:
            raise ErreurChaine("chaîne trop courte")
        return v[len(v) - prog[2]:]
    if t == "remplace":
        return v.replace(prog[2], prog[3])
    if t == "retire":
        return "".join(c for c in v if c not in prog[2])
    raise ErreurChaine(f"brique inconnue : {t}")


def taille(prog):
    if prog[0] in ("arg", "cst"):
        return 1
    if prog[0] == "concat":
        return 1 + taille(prog[1]) + taille(prog[2])
    if prog[0] == "par_mots":
        return 1 + taille(prog[1]) + taille(prog[2])
    return 1 + taille(prog[1])


def en_texte(prog):
    t = prog[0]
    if t == "arg":
        return "s"
    if t == "cst":
        return repr(prog[1])
    if t == "concat":
        return f"(concat {en_texte(prog[1])} {en_texte(prog[2])})"
    if t == "par_mots":
        return f"(par_mots {en_texte(prog[1])} {en_texte(prog[2])} {prog[3]!r})"
    if t == "morceau":
        return f"(morceau {en_texte(prog[1])} {prog[2]!r} {prog[3]})"
    if t in ("avant", "apres"):
        return f"({t} {en_texte(prog[1])} {prog[2]!r})"
    if t in ("prefixe", "suffixe"):
        return f"({t} {en_texte(prog[1])} {prog[2]})"
    if t == "remplace":
        return f"(remplace {en_texte(prog[1])} {prog[2]!r} {prog[3]!r})"
    if t == "retire":
        return f"(retire {en_texte(prog[1])} {prog[2]!r})"
    return f"({t} {en_texte(prog[1])})"


def echecs(prog, exemples):
    """Les exemples (entrée, sortie) que le programme ne reproduit pas."""
    mauvais = []
    for x, y in exemples:
        try:
            ok = evaluer(prog, x) == y
        except ErreurChaine:
            ok = False
        if not ok:
            mauvais.append((x, y))
    return mauvais


def _litteraux(exemples):
    """Constantes proposées, lues dans les exemples seuls : suites de ponctuation vues dans les
    entrées/sorties (séparateurs, affixes), chaîne vide."""
    lits = set()
    for x, y in exemples:
        for texte in (x, y):
            for run in re.findall(r"[^\w]+", texte):
                if len(run) <= 4:
                    lits.add(run)
    lits.add("")
    return sorted(lits)[:14]


def _jointures(exemples):
    """Jointures proposées pour le lieur « par_mots », lues dans les exemples : le recollement
    usuel par espace, les suites de ponctuation/espace vues dans les sorties, la chaîne vide.
    Bornées en nombre : chaque jointure multiplie les candidats du lieur."""
    joints = [" ", ""]
    for lit in _litteraux(exemples):
        if lit and len(lit) <= 3 and not any(c.isalnum() for c in lit):
            for j in (lit, lit + " ", " " + lit):
                if j not in joints:
                    joints.append(j)
    return joints[:6]


def _variantes(exemples):
    """Transformations unaires instanciées (briques à paramètres) déduites des exemples.
    Les remplacements, les plus nombreux, viennent en dernier."""
    xs = [x for x, _ in exemples]
    seps = [s for s in SEPARATEURS if any(s in x for x in xs)]
    var = [("maj",), ("min",), ("cap",), ("inv",), ("trim",)]
    for sep in seps:
        for k in (1, 2, -1, -2):
            var.append(("morceau", sep, k))
        var.append(("avant", sep))
        var.append(("apres", sep))
    for n in (1, 2, 3, 4):
        var.append(("prefixe", n))
        var.append(("suffixe", n))
    depuis = seps + [c for c in VOYELLES if any(c in x for x in xs)]
    var += [("remplace", a, b) for a in depuis for b in REMPLACE_VERS if a != b]
    # caractères présents dans des entrées mais dans AUCUNE sortie : candidats à retirer en bloc
    # (voyelles d'une tâche « sans voyelles », chiffres, espaces…) — lu dans les exemples, pas deviné.
    disparus = sorted({c for x in xs for c in x} - {c for _, y in exemples for c in y})
    if 0 < len(disparus) <= 10:
        var.append(("retire", "".join(disparus)))
    return var


def _empreinte(exemples):
    """Empreinte du LANGAGE induit par les exemples : variantes instanciables et littéraux
    proposables. Deux jeux d'exemples de même empreinte offrent exactement les mêmes programmes
    candidats — ajouter un exemple qui ne change pas l'empreinte ne peut pas débloquer une
    synthèse qui vient d'échouer, seulement la rendre plus chère."""
    return (tuple(_variantes(exemples)), tuple(_litteraux(exemples)))


def synthetiser(exemples, taille_max=7, budget=600_000):
    """Plus petit programme cohérent avec les exemples, par énumération ascendante avec équivalence
    observationnelle (comme synthese.synthetiser). Renvoie {programme, cout, epuise} ; programme
    None si rien dans la taille ou le budget. « epuise » vaut True quand l'espace a été fermé
    (tous les paliers énumérés, ou deux paliers consécutifs sans aucun vecteur nouveau — la
    banque est alors close : aucun palier supérieur ne peut plus rien produire), False quand
    c'est le budget qui a coupé la recherche."""
    xs = [x for x, _ in exemples]
    cible = tuple(y for _, y in exemples)
    m = len(xs)
    cout = 0
    banques = {}
    vus = set()
    pendant = None  # défini avant le try : un _Budget peut couper dès la phase initiale
    stagnants = 0

    def ajouter(t, prog):
        nonlocal cout
        cout += m  # chaque candidat essayé coûte m évaluations, réussi ou non (modèle de synthese.py)
        if cout > budget:
            raise _Budget
        try:
            vec = tuple(evaluer(prog, x) for x in xs)
        except ErreurChaine:
            return None
        if vec in vus:
            return None
        vus.add(vec)
        banques.setdefault(t, {})[vec] = prog
        return prog if vec == cible else None

    try:
        if ajouter(1, ("arg",)):
            return {"programme": ("arg",), "cout": cout, "epuise": False}
        for lit in _litteraux(exemples):
            if ajouter(1, ("cst", lit)):
                return {"programme": ("cst", lit), "cout": cout, "epuise": False}
        variantes = _variantes(exemples)
        decomp_rejetes = set()

        def essayer_decomp(prog):
            """Un candidat issu de la décomposition passe par le MÊME contrôle que ceux d'ajouter :
            évaluation complète par evaluer (garde MAX_LONG comprise), coût compté, budget gardé.
            Un candidat qui lève ErreurChaine est rejeté et mémorisé : la décomposition ne le
            reproposera pas."""
            nonlocal cout
            cout += m
            if cout > budget:
                raise _Budget
            try:
                vec = tuple(evaluer(prog, x) for x in xs)
            except ErreurChaine:
                vec = None
            if vec == cible:
                return prog
            decomp_rejetes.add(prog)
            return None

        def decomposition():
            """cible = A concat B : pour chaque vecteur A connu, le reste requis se calcule et se
            cherche dans l'index global (et symétriquement en suffixe). Évite l'énumération des paires.
            Renvoie le PLUS PETIT candidat valide parmi ceux que les banques actuelles permettent
            (chaque candidat est réévalué par essayer_decomp)."""
            index = {}
            for t2, banque in banques.items():
                for vec, prog in banque.items():
                    index.setdefault(vec, (t2, prog))
            meilleur = None
            for vec_a, (ta, pa) in list(index.items()):
                if ta > taille_max - 2 or all(v == "" for v in vec_a):
                    continue
                candidats = []
                if all(y.startswith(a) for a, y in zip(vec_a, cible)):
                    reste = tuple(y[len(a):] for a, y in zip(vec_a, cible))
                    if reste in index and ta + index[reste][0] + 1 <= taille_max:
                        candidats.append(("concat", pa, index[reste][1]))
                if all(y.endswith(a) and len(y) > len(a) for a, y in zip(vec_a, cible)):
                    reste = tuple(y[:len(y) - len(a)] for a, y in zip(vec_a, cible))
                    if reste in index and ta + index[reste][0] + 1 <= taille_max:
                        candidats.append(("concat", index[reste][1], pa))
                for prog in candidats:
                    if prog not in decomp_rejetes and essayer_decomp(prog) is not None:
                        if meilleur is None or taille(prog) < taille(meilleur):
                            meilleur = prog
            return meilleur

        # « pendant » : candidat de décomposition plus grand que le palier courant, gardé en
        # attente — rendu seulement lorsque l'énumération atteint sa taille sans avoir trouvé
        # plus petit, ou si le budget s'épuise (un programme cohérent vaut mieux qu'un échec).
        # « stagnants » : paliers consécutifs sans aucun vecteur nouveau ; à 2, la banque est
        # close (les compositions unaires repartent du palier précédent, les concaténations à
        # feuille des banques existantes, la décomposition de l'index global — plus rien ne
        # peut apparaître aux paliers supérieurs) et l'espace est épuisé par fermeture.
        for t in range(2, taille_max + 1):
            avant_palier = len(vus)
            if pendant is not None and taille(pendant) <= t:
                return {"programme": pendant, "cout": cout, "epuise": False}
            if t >= 3:
                prog = decomposition()
                if prog is not None:
                    if taille(prog) <= t:
                        return {"programme": prog, "cout": cout, "epuise": False}
                    if pendant is None or taille(prog) < taille(pendant):
                        pendant = prog
            if t >= 3:  # concaténations dont un côté est une feuille (constante ou entrée) : les
                # intermédiaires utiles à la décomposition ; les autres paires sont son affaire.
                for i in range(1, t - 1):
                    j = t - 1 - i
                    if i in banques and j in banques and (i == 1 or j == 1):
                        for pa in list(banques[i].values()):
                            for pb in list(banques[j].values()):
                                r = ajouter(t, ("concat", pa, pb))
                                if r:
                                    return {"programme": r, "cout": cout, "epuise": False}
            if t >= 4:  # lieur sur les mots : (« par_mots », source, programme-mot, jointure) —
                # taille = 1 + taille(source) + taille(programme-mot), la jointure est un
                # paramètre lu dans les exemples, comme les séparateurs de « morceau ».
                # Énuméré AVANT les variantes unaires : cette boucle est la plus chère du
                # palier (jusqu'à 1 000 programmes × toutes les variantes) et elle épuisait
                # le budget avant que le lieur soit seulement essayé (initiales : programme
                # présent dans les banques, atteint à 832 k évaluations contre 600 k de
                # budget). Le programme-mot vient des banques de tailles inférieures
                # (jamais un par_mots : pas d'imbrication) ; sources et programmes-mots
                # sont bornés par palier pour garder l'énumération finie.
                joints = _jointures(exemples)
                for tm in range(1, t - 1):
                    ts = t - 1 - tm
                    if ts < 1 or ts not in banques or tm not in banques:
                        continue
                    for ps in list(banques[ts].values())[:12]:
                        for pm in list(banques[tm].values())[:400]:
                            if pm[0] == "par_mots":
                                continue
                            for joint in joints:
                                r = ajouter(t, ("par_mots", ps, pm, joint))
                                if r:
                                    return {"programme": r, "cout": cout, "epuise": False}
            for prog in list(banques.get(t - 1, {}).values())[:1000]:
                for var in variantes:
                    r = ajouter(t, (var[0], prog) + var[1:])
                    if r:
                        return {"programme": r, "cout": cout, "epuise": False}
            for t2 in list(banques):
                if len(banques[t2]) > MAX_BANQUE:
                    banques[t2] = dict(list(banques[t2].items())[:MAX_BANQUE])
            if len(vus) == avant_palier:
                stagnants += 1
                if stagnants >= 2:
                    break  # espace épuisé par fermeture de la banque
            else:
                stagnants = 0
    except _Budget:
        if pendant is not None:
            return {"programme": pendant, "cout": cout, "epuise": False}
        return {"programme": None, "cout": cout, "epuise": False}
    if pendant is not None:
        return {"programme": pendant, "cout": cout, "epuise": False}
    return {"programme": None, "cout": cout, "epuise": True}


def _induire_impl(pool_apprentissage, pool_validation, n_init=4, max_exemples=48, taille_max=7,
                  budget=600_000, budget_total=3_000_000, patience=3):
    exemples = list(pool_apprentissage[:n_init])
    reste = list(pool_apprentissage[n_init:])
    verifies = []  # cas consommés qu'un candidat précédent a réussis : un NOUVEAU candidat doit
    # rester cohérent avec eux aussi — sinon on peut accepter un programme qui contredit une
    # étiquette déjà connue (ils sont revérifiés à chaque tour, sans être recomptés).
    consommes = len(exemples)
    cout, tours = 0, 0
    candidat = None
    sans_progres = 0  # synthèses consécutives sans candidat ET sans progrès du langage
    while True:
        tours += 1
        # Budget d'abstention adaptatif (jalon 2) : le budget par synthèse décroît de moitié à
        # chaque échec sans progrès du langage, et un budget total plafonne l'induction. Une
        # tâche acquérable trouve son premier candidat au budget plein (le compteur repart à
        # zéro dès qu'un candidat est trouvé) ; une tâche impossible n'épuise plus 45 synthèses
        # pleines avant d'abstenir. Ajouter des exemples ne sert que s'ils changent le langage
        # (empreinte) : sinon l'ensemble cohérent ne peut que rétrécir, en coûtant plus cher.
        part = min(budget // (2 ** min(sans_progres, 3)), budget_total - cout)
        if part <= 0:
            return {"programme": None, "texte": None, "candidat": candidat, "consommes": consommes,
                    "cout": cout, "tours": tours, "abstention": True,
                    "raison": "budget total d'abstention adaptatif épuisé",
                    "exactitude_validation": None}
        r = synthetiser(exemples, taille_max=taille_max, budget=part)
        cout += r["cout"]
        prog = r["programme"]
        if prog is None:
            changement = bool(reste) and _empreinte(exemples + [reste[0]]) != _empreinte(exemples)
            if not changement:
                sans_progres += 1
            if r["epuise"] and not changement:
                return {"programme": None, "texte": None, "candidat": candidat,
                        "consommes": consommes, "cout": cout, "tours": tours, "abstention": True,
                        "raison": "aucun programme dans la taille (espace épuisé par fermeture)",
                        "exactitude_validation": None}
            if sans_progres > patience or not reste or len(exemples) >= max_exemples:
                return {"programme": None, "texte": None, "candidat": candidat,
                        "consommes": consommes, "cout": cout, "tours": tours, "abstention": True,
                        "raison": "aucun programme : arrêt adaptatif (synthèses répétées sans "
                                  "progrès du langage)",
                        "exactitude_validation": None}
            exemples.append(reste.pop(0))
            consommes += 1
            continue
        sans_progres = 0
        candidat = prog
        vus_synthese = len(exemples)
        mauvais = None
        for cas in list(verifies):
            if echecs(prog, [cas]):
                mauvais = cas
                verifies.remove(cas)
                break
        while mauvais is None and reste:
            cas = reste.pop(0)
            consommes += 1
            if echecs(prog, [cas]):
                mauvais = cas
                break
            verifies.append(cas)
        if mauvais is not None:
            exemples.append(mauvais)
            if len(exemples) > max_exemples:
                return {"programme": None, "texte": None, "candidat": candidat, "consommes": consommes,
                        "cout": cout, "tours": tours, "abstention": True,
                        "raison": "trop de contre-exemples", "exactitude_validation": None}
            continue
        # réservoir d'apprentissage épuisé sans contre-exemple : porte de validation
        if pool_validation:
            faux = len(echecs(prog, pool_validation))
            if faux:
                return {"programme": None, "texte": None, "candidat": candidat, "consommes": consommes,
                        "cout": cout, "tours": tours, "abstention": True,
                        "raison": f"validation tenue à part : {faux}/{len(pool_validation)} faux",
                        "exactitude_validation": 1.0 - faux / len(pool_validation)}
        return {"programme": prog, "texte": en_texte(prog), "candidat": candidat,
                "consommes": consommes, "vus_synthese": vus_synthese,
                "cout": cout, "tours": tours, "abstention": False,
                "raison": "", "exactitude_validation": 1.0 if pool_validation else None}


def induire(pool_apprentissage, pool_validation, n_init=4, max_exemples=48, taille_max=7,
            budget=600_000, budget_total=3_000_000, patience=3, journal=None):
    """Boucle complète, calquée sur apprendre.induire : synthèse sur les exemples tirés, vérification
    séquentielle sur les cas neufs du réservoir d'apprentissage (le premier contre-exemple rejoint les
    exemples), puis porte de validation sur les cas tenus à part — jamais réinjectés. 100 % à la porte,
    sinon abstention. Budget d'abstention adaptatif : voir _induire_impl. Renvoie {programme, texte,
    candidat, consommes, cout, tours, abstention, raison, exactitude_validation}. « candidat » :
    dernier programme cohérent avec l'apprentissage, même rejeté à la porte (pour mesurer ce que
    l'abstention a évité). Si « journal » (un callable) est fourni, il reçoit en fin d'induction un
    événement {type: acquisition|abstention, cout, tours, consommes, raison, programme} — c'est la
    journalisation du coût d'abstention demandée au jalon 2, que l'appelant peut verser au carnet."""
    r = _induire_impl(pool_apprentissage, pool_validation, n_init=n_init, max_exemples=max_exemples,
                      taille_max=taille_max, budget=budget, budget_total=budget_total,
                      patience=patience)
    if journal is not None:
        journal({"type": "abstention" if r["abstention"] else "acquisition",
                 "cout": r["cout"], "tours": r["tours"], "consommes": r["consommes"],
                 "raison": r["raison"], "programme": r["texte"]})
    return r
