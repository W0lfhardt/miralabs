"""Génération de cas d'entraînement par mutation, pour les familles au générateur trop étroit.

Constat (journal du noyau, 27/12/2026) : 42 refus « famille_refusee » (39 familles distinctes), tous de la forme
« N cas seulement » (N de 3 à 56) : le `generer` du professeur ne couvre qu'un petit nombre de combinaisons
(ex. arrangements : n dans [5, 10], k dans [2, 5], soit 24 cas valides), sous le seuil de 60 d'apprendre.py et
loin des 300 cas différents exigés par la consigne au professeur (cours.py). La famille est alors refusée
entière, alors que son oracle, lui, sait répondre bien au-delà de l'enveloppe du générateur.

Principe : partir des cas du générateur (graines), fabriquer des points mutants (voisins ±1, ±2, doublement,
moitié, et tirage dans une enveloppe élargie), puis ne garder que les points où l'oracle du professeur répond
ET concorde avec l'« indice » de la famille quand il est lisible. Ce second garde-fou reprend la leçon de
l'épreuve élargie (epreuve.py) : hors du domaine du générateur, un oracle peut perdre son sens (k > n, seuil
au-delà du maximum…) ; un point où la formule du professeur contredit l'oracle est donc écarté, jamais appris.
Les points sont soumis au bac à sable par paquets (mode « points ») : un oracle trop lent sur un paquet ne
fait perdre que ce paquet, pas la famille.

Aucun cas inventé de toutes pièces : chaque cas retenu est calculé par l'oracle du professeur dans le bac à
sable, exactement comme les cas du générateur.
"""
import json, random
from collections import Counter

import bac_a_sable, dsl, synthese as S

CIBLE = 600          # pool + validation demandés par apprendre.apprendre_programme (N_POOL + N_VALID)
SEUIL = 300          # minimum de cas différents exigé par la consigne au professeur (cours.py)
MAX_POINTS = 2000    # plafond de points soumis à l'oracle par famille
PAQUET = 100         # points par tâche du bac à sable (isole les oracles trop lents)


def _entiers(inst, noms):
    return all(isinstance(inst["p"].get(k), int) and not isinstance(inst["p"].get(k), bool) for k in noms)


def points_mutes(instances, noms, graine, cible=CIBLE, max_points=MAX_POINTS):
    """Points candidats (dicts de paramètres entiers), déterministes à graine fixe, hors des cas déjà vus.

    Trois sources, dans l'ordre : voisins des graines (±1, ±2, ×2, moitié — un paramètre à la fois), valeurs
    limites (0, 1, 2, 3) substituées à un paramètre, puis tirage aléatoire dans l'enveloppe élargie
    (chaque borne étendue d'une fois l'étendue observée, au moins de 10 côté maximum).
    """
    graines = [i["p"] for i in instances if _entiers(i, noms)]
    if not graines:
        return []
    rng = random.Random(graine)
    vus = {tuple(p[k] for k in noms) for p in graines}
    out = []

    def ajouter(p):
        cle = tuple(p[k] for k in noms)
        if cle not in vus and len(out) < max_points:
            vus.add(cle)
            out.append({k: p[k] for k in noms})
            return True
        return False

    # Couche 1 : voisins des graines (un paramètre à la fois).
    couche = []
    for p in graines:
        for k in noms:
            v = p[k]
            for nv in (v - 2, v - 1, v + 1, v + 2, v * 2, v // 2, 0, 1, 2, 3):
                if nv != v:
                    q = dict(p)
                    q[k] = nv
                    couche.append(q)
    # Couches 2 à 4 : tirages dans des enveloppes de plus en plus élargies. Les oracles par énumération
    # (arrangements, combinaisons…) coûtent d'autant plus cher que les valeurs sont grandes, et le bac à
    # sable plafonne chaque appel à 2 s : chaque couche est triée par somme croissante, pour remplir la
    # cible avec les points les moins chers avant d'atteindre les points coûteux.
    stats = {k: (min(p[k] for p in graines), max(p[k] for p in graines)) for k in noms}
    couches = [couche]
    for facteur in (1, 3, 6):
        bornes = {}
        for k in noms:
            lo, hi = stats[k]
            etendue = max(hi - lo, 1)
            bornes[k] = (lo - etendue, hi + max(facteur * etendue, 10 * facteur))
        tirage, essais = [], 0
        while len(tirage) < max_points // 2 and essais < max_points * 2:
            essais += 1
            tirage.append({k: rng.randint(*bornes[k]) for k in noms})
        couches.append(tirage)
    for couche in couches:
        couche.sort(key=lambda p: sum(abs(p[k]) for k in noms))
        for p in couche:
            ajouter(p)
    return out


def _concordants(famille, instances):
    """Ne garde que les instances où l'indice du professeur (s'il est lisible) concorde avec l'oracle.

    Renvoie (retenues, ecartes). Premier filtre, indice ou pas : la réponse doit être lisible par
    l'apprenant (dsl.lire_valeur) — un mutant peut pousser l'oracle au-delà de ce que le DSL peut
    représenter (entier au-delà de LIM_BITS, p. ex. une factorielle élargie), alors que le bac à sable,
    lui, accepte la valeur. Sans indice lisible, les instances lisibles sont toutes retenues :
    l'oracle fait foi, comme pour les cas du générateur.
    """
    retenues, ecartes = [], 0
    for inst in instances:
        try:
            dsl.lire_valeur(inst["r"])
            retenues.append(inst)
        except Exception:
            ecartes += 1
    instances = retenues
    indice = famille.get("indice")
    if not indice:
        return instances, ecartes
    try:
        arbre = dsl.lire(indice, famille["emplacements"], set())
    except Exception:
        return instances, ecartes
    retenues = []
    for inst in instances:
        try:
            attendu = dsl.lire_valeur(inst["r"])
            obtenu = dsl.evaluer(arbre, tuple(dsl.norm(inst["p"][k]) for k in famille["emplacements"]), {})
            ok = obtenu is not None and S._egal(obtenu, attendu)
        except Exception:
            ok = False
        if ok:
            retenues.append(inst)
        else:
            ecartes += 1
    return retenues, ecartes


def diversite(instances, noms):
    """Mesures de diversité d'un jeu de cas : cas distincts, réponses distinctes, couverture par emplacement."""
    return {
        "cas_distincts": len({json.dumps(i["p"], sort_keys=True) for i in instances}),
        "reponses_distinctes": len({json.dumps(i["r"], sort_keys=True, default=str) for i in instances}),
        "couverture": {k: len({i["p"].get(k) for i in instances}) for k in noms},
    }


def completer(famille, instances, graine=55_000, cible=CIBLE, executer=None):
    """Complète les cas d'une famille par mutation jusqu'à `cible` cas distincts (ou épuisement des points).

    `instances` : cas déjà produits par le générateur (format du bac à sable : [{"p": ..., "r": ...}]).
    Renvoie (instances_complétées, stats) ; les cas d'origine sont toujours conservés en tête, inchangés.
    """
    executer = executer or bac_a_sable.executer
    noms = famille["emplacements"]
    stats = {"avant": len(instances), "points_soumis": 0, "points_retenus": 0,
             "ecartes_indice": 0, "paquets_perdus": 0}
    if len(instances) >= cible:
        stats["apres"] = len(instances)
        return instances, stats
    candidats = points_mutes(instances, noms, graine, cible=cible)
    vus = {json.dumps(i["p"], sort_keys=True) for i in instances}
    sortie = list(instances)
    for i in range(0, len(candidats), PAQUET):
        if len(sortie) >= cible:
            break
        paquet = candidats[i:i + PAQUET]
        stats["points_soumis"] += len(paquet)
        tache = {"id": famille["id"], "code": famille["code"], "graine": 0,
                 "n": len(paquet), "points": paquet}
        try:
            res = executer([tache], delai=180)[famille["id"]]
        except Exception:
            stats["paquets_perdus"] += 1
            continue
        if res.get("erreur"):
            stats["paquets_perdus"] += 1
            continue
        neufs = [inst for inst in res["instances"]
                 if json.dumps(inst["p"], sort_keys=True) not in vus]
        for inst in neufs:
            vus.add(json.dumps(inst["p"], sort_keys=True))
        gardes, ecartes = _concordants(famille, neufs)
        stats["ecartes_indice"] += ecartes
        stats["points_retenus"] += len(gardes)
        sortie.extend(gardes)
    stats["apres"] = len(sortie)
    stats.update(diversite(sortie, noms))
    return sortie, stats
