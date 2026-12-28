"""Boucle d'apprentissage du noyau (domaine : calcul et logique).

Pour chaque famille enseignée :
1. le code du professeur (générateur + oracle par définition) tourne dans le bac à sable : cas neufs à volonté ;
2. Mira apprend la PROCÉDURE par induction de programme guidée par contre-exemples :
   hypothèse la plus simple cohérente -> vérification sur des cas neufs -> le premier contre-exemple rejoint
   les exemples -> nouvelle hypothèse ; chaque cas consommé est compté (vitesse d'apprentissage) ;
   trois recettes sont mesurées : « indice » (formule du professeur vérifiée), « seul », « biblio » (avec les
   compétences déjà acquises comme opérations) ;
3. la compétence promue est validée sur 200 cas jamais consommés -> niveau « recoupé » si tout concorde ;
4. Mira apprend à RECONNAÎTRE la famille (squelette E5 + lexique) et le RÔLE de chaque nombre (contextes) ;
5. calibration : routage et rôles réglés par validation croisée (formulation ou famille retirée), pour viser
   une précision de 97 % et s'abstenir au-delà.
"""
import itertools, json, math, re, sys, time
from collections import Counter
from pathlib import Path

import bac_a_sable, dsl, mutation, perception as P, synthese as S
from memoire import Memoire

EMPL = re.compile(r"\{(\w+)\}")
N_POOL, N_VALID = 400, 200
REGLAGES = {"n_init": 3, "n_verif": 20, "max_exemples": 14, "budget": 3_000_000, "taille_max": 11}


def rendre(modele, p):
    morceaux, spans, pos, i = [], {}, 0, 0
    for m in EMPL.finditer(modele):
        avant = modele[i:m.start()]
        morceaux.append(avant)
        pos += len(avant)
        v = str(p[m.group(1)])
        spans[m.group(1)] = (pos, pos + len(v))
        morceaux.append(v)
        pos += len(v)
        i = m.end()
    morceaux.append(modele[i:])
    return "".join(morceaux), spans


def defaut_modele(modele, emplacements, instances):
    if sorted(EMPL.findall(modele)) != sorted(emplacements):
        return "emplacements incohérents"
    for inst in instances[:8]:
        texte, spans = rendre(modele, inst["p"])
        lus = {d: v for v, d, f in P.nombres(texte)}
        for nom, (d, f) in spans.items():
            if lus.get(d) != inst["p"][nom]:
                return f"emplacement {nom} illisible dans « {texte[:80]} »"
    return None


def contextes_emplacements(modele, emplacements, instances):
    out = []
    for inst in instances:
        texte, spans = rendre(modele, inst["p"])
        par_debut = {d: c for v, d, f, c in P.contextes(texte)}
        for i, nom in enumerate(emplacements):
            out.append((i, par_debut[spans[nom][0]]))
    return out


def centroide(compteurs):
    """Sommes des caractéristiques de contexte d'un emplacement (statistiques du modèle bayésien)."""
    c = Counter()
    for x in compteurs:
        c.update(x)
    return dict(c)


def scores_bayes(caract, stats, alpha=0.1):
    """Log-rapport de vraisemblance « cet emplacement » contre « les autres emplacements » (bayésien naïf)."""
    vocab = len(set().union(*[set(s) for s in stats])) or 1
    totaux = [sum(s.values()) for s in stats]
    out = []
    for j, s in enumerate(stats):
        tot_o = sum(totaux) - totaux[j]
        v = 0.0
        for f, x in caract.items():
            autres = sum(st.get(f, 0) for k, st in enumerate(stats) if k != j)
            pj = (s.get(f, 0) + alpha) / (totaux[j] + alpha * vocab)
            po = (autres + alpha) / (tot_o + alpha * vocab)
            v += x * math.log(pj / po)
        out.append(v)
    return out


def assigner(ctx, centroides, k=3):
    """Meilleures affectations nombres -> emplacements (somme des scores bayésiens)."""
    n, m = len(ctx), len(centroides)
    if n < m:
        return []
    if m == 1:
        sc = [[P.cosinus(c[3], centroides[0])] for c in ctx]
    else:
        sc = [scores_bayes(c[3], centroides) for c in ctx]
    cands = sorted(((sum(sc[perm[j]][j] for j in range(m)) / max(m, 1), perm)
                    for perm in itertools.permutations(range(n), m)), reverse=True)
    return cands[:k]


def exemple(inst, noms):
    return tuple(dsl.norm(inst["p"][n]) for n in noms), dsl.lire_valeur(inst["r"])


def traits(args):
    """Description grossière d'une entrée : ordre de grandeur et signe de chaque argument, cas limites, égalités."""
    import math
    out = []
    for a in args:
        if isinstance(a, tuple):
            out += [math.log1p(len(a)), float(len(set(a)) < len(a)), float(list(a) == sorted(a))]
            continue
        v = float(a) if not isinstance(a, bool) else float(a)
        out += [math.copysign(math.log1p(abs(v)), v), float(v == 0), float(v == 1), float(v != int(v))]
    for i in range(len(args)):
        for j in range(i + 1, len(args)):
            out.append(float(args[i] == args[j]))
            if not isinstance(args[i], tuple) and not isinstance(args[j], tuple):
                out.append(float(args[i] < args[j]))
    return out


def _dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def induire(fam, pool, mode, biblio, signatures, reg=REGLAGES):
    """Cherche un programme du DSL pour une famille, à partir des cas du professeur (pool), en payant chaque cas.

    mode « indice » : part de la formule du professeur ; « seul » : synthèse sans bibliothèque ;
    « biblio » : synthèse qui peut appeler les compétences déjà acquises (biblio, signatures).
    Boucle (40 tours au plus) : synthèse sur les exemples tirés (grammaire apprise d'abord, complète ensuite),
    puis vérification séquentielle sur reg["n_verif"] nouveaux cas ; un contre-exemple rejoint les exemples et on
    recommence. Renvoie {programme (ou None), consommes, cout, secondes, trace}.
    """
    noms = fam["emplacements"]
    reste = list(pool)
    consommes = 0
    cout = 0
    debut = time.time()
    trace = []
    vus_x = []

    def tirer():
        nonlocal consommes
        if not reste:
            raise StopIteration
        consommes += 1
        ex = exemple(reste.pop(0), noms)
        vus_x.append(traits(ex[0]))
        return ex

    def tirer_verif():
        """Cas de vérification : au hasard, ou (recette 'divers') le plus éloigné des cas déjà vus parmi les
        prochaines entrées non étiquetées (seule l'étiquette coûte : regarder une question est gratuit)."""
        nonlocal consommes
        if reg.get("verif") != "divers" or not vus_x:
            return tirer()
        fen = min(len(reste), reg.get("fenetre", 32))
        if fen == 0:
            raise StopIteration
        cands = [traits(exemple(reste[j], noms)[0]) for j in range(fen)]
        j = max(range(fen), key=lambda j: min(_dist(cands[j], v) for v in vus_x))
        consommes += 1
        ex = exemple(reste.pop(j), noms)
        vus_x.append(cands[j])
        return ex

    exemples, prog = [], None
    if mode == "indice":
        try:
            prog = dsl.lire(fam.get("indice") or "", noms, biblio)
        except dsl.Erreur as e:
            trace.append(f"indice illisible : {e}")
    try:
        for _ in range(40):
            if prog is None:
                while len(exemples) < reg["n_init"]:
                    exemples.append(tirer())
                kw = dict(taille_max=reg["taille_max"], constantes=reg.get("constantes", (0, 1, 2, 3, 10, 100)))
                bib, sig = (biblio, signatures) if mode == "biblio" else (None, None)
                r = None
                prio = reg.get("ops_prioritaires") if reg.get("priorite") == "apprise" else None
                if prio:  # 1) grammaire apprise : opérations déjà utiles dans les méthodes acquises (type DreamCoder)
                    interdits = tuple(o for o in dsl.OPS if o not in prio)
                    r = S.synthetiser(exemples, len(noms), bib, sig, budget=int(reg["budget"] * 0.6),
                                      interdits=interdits, **kw)
                    cout += r["cout"]
                if r is None or r["programme"] is None:  # 2) grammaire complète
                    r2 = S.synthetiser(exemples, len(noms), bib, sig,
                                       budget=int(reg["budget"] * (0.4 if prio else 1)), **kw)
                    cout += r2["cout"]
                    r = r2
                else:
                    r = dict(r, cout=0)
                prog = r["programme"]
                if prog is None:
                    if len(exemples) >= reg["max_exemples"]:
                        trace.append("aucun programme dans le budget")
                        break
                    exemples.append(tirer())
                    continue
            mauvais = []
            for _ in range(reg["n_verif"]):  # vérification séquentielle : arrêt au premier contre-exemple
                cas = tirer_verif()
                if S.echecs(prog, [cas], biblio):
                    mauvais = [cas]
                    break
            if not mauvais:
                return {"programme": prog, "consommes": consommes, "cout": cout,
                        "secondes": round(time.time() - debut, 2), "trace": trace}
            trace.append(f"contre-exemple pour {dsl.en_texte(prog, noms)}")
            exemples.append(mauvais[0])
            prog = None
            if len(exemples) > reg["max_exemples"]:
                trace.append("trop d'exemples")
                break
    except StopIteration:
        trace.append("réserve de cas épuisée")
    return {"programme": None, "consommes": consommes, "cout": cout, "secondes": round(time.time() - debut, 2), "trace": trace}


def constantes_apprises(mem, extra=(), n=10):
    """Constantes rencontrées dans les formules déjà vues (indices des cours, méthodes acquises)."""
    c = Counter()
    actives = mem.competences_actives()  # seulement le déjà acquis : pas l'indice du cours en cours
    textes = [(mem.famille(f) or {}).get("indice") or "" for f in actives]
    textes += [c_["programme"] for c_ in actives.values()]
    for t in textes:
        for j in re.findall(r"(?<![\w/])-?\d+(?![\w/])", t or ""):
            v = int(j)
            if abs(v) <= 1000:
                c[v] += 1
    base = [0, 1, 2, 3, 10, 100]
    return tuple(base + [v for v, _ in c.most_common() if v not in base][:n - len(base) if n > len(base) else 0][:4])


BASE_OPS = ("add", "sub", "mul", "div", "si", "egal", "inf")


def ops_apprises(programmes):
    """Grammaire apprise : opérations présentes dans les méthodes déjà acquises, plus l'arithmétique de base."""
    ops = set(BASE_OPS)
    for t in programmes:
        ops |= {w for w in re.findall(r"\(([a-z_]+)", t or "") if w in dsl.OPS}
    return tuple(sorted(ops))


def epreuve_elargie(f, reussis, mem, arbres):
    """Écarte les programmes réfutés hors des seuls cas du générateur (epreuve.py) : un programme plus court peut
    concorder avec tous ces cas par coïncidence (23/12 : « premiers jumeaux » appris comme premier(n + ndiv(n)) sur
    n = 6k − 1). Seulement s'il y a un autre candidat et un indice du professeur lisible ; si tous sont réfutés, ou si
    l'épreuve ne peut pas se faire, le choix habituel reste (rien n'est retiré à l'aveugle)."""
    if len(reussis) < 2 or not f.get("indice"):
        return reussis, None
    try:
        import epreuve
        ind = dsl.lire(f["indice"], f["emplacements"], set(arbres))
        cas = epreuve.cas_elargis({f["id"]: f})[f["id"]]
        if not cas:
            return reussis, "impossible"
        refutes = {m: epreuve.refutation(r["programme"], ind, cas, f["emplacements"], arbres)[0] for _, m, r in reussis}
    except Exception as e:  # bac à sable indisponible, indice illisible… : choix habituel
        return reussis, f"impossible ({type(e).__name__})"
    gardes = [x for x in reussis if refutes[x[1]] == 0]
    if gardes and len(gardes) < len(reussis):
        mem.noter("candidat_refute_epreuve_elargie", famille=f["id"], desaccords=refutes)
        return gardes, {"refutes": {m: d for m, d in refutes.items() if d}}
    return reussis, {"refutes": {}}


def apprendre_programme(chemin, mem=None, e5=None, source=None):
    """Apprend les familles d'un cours du professeur (fichier JSON) : pour chaque famille nouvelle, cas produits par
    son code dans le bac à sable, formulations vérifiées, puis induction dans les trois modes (indice, seul, biblio).
    Un candidat n'est retenu que s'il réussit les n_valid cas jamais consommés et l'épreuve élargie ; le plus court
    est promu (à égalité, « seul »). Les formulations sont enregistrées même sans compétence (Mira reconnaîtra la
    famille et s'abstiendra). Renvoie le bilan, une ligne par famille.
    """
    mem = mem or Memoire()
    e5 = e5 or P.E5()
    donnees = json.loads(Path(chemin).read_text())
    familles = [f for f in donnees.get("familles", []) if isinstance(f, dict) and f.get("id")]
    source = source or f"codex:{Path(chemin).name}"
    taches = [{"id": f["id"], "code": f["code"], "graine": 1000 + i, "n": N_POOL + N_VALID} for i, f in enumerate(familles)]
    print(f"bac à sable : {len(taches)} familles", flush=True)
    sorties = bac_a_sable.executer(taches, delai=900)
    bilan = []
    for i, f in enumerate(familles):
        fid = f["id"]
        s = sorties[fid]
        if mem.competence(fid):
            continue  # déjà acquise : pas de réapprentissage
        if not s["erreur"] and len(s["instances"]) < mutation.SEUIL:
            # Générateur trop étroit (cours.py exige 300 cas différents) : compléter par mutation des cas
            # existants, validés par l'oracle dans le bac à sable (mutation.py). En cas d'échec de la
            # complétion, le flux historique continue : refus seulement sous 60 cas.
            try:
                completees, stats_mut = mutation.completer(f, s["instances"], graine=55_000 + i)
                if len(completees) > len(s["instances"]):
                    mem.noter("famille_completee_mutation", famille=fid, **stats_mut)
                    s = {"id": fid, "instances": completees, "erreur": None}
            except Exception as e:
                mem.noter("mutation_en_echec", famille=fid, erreur=f"{type(e).__name__}: {e}"[:200])
        if s["erreur"] or len(s["instances"]) < 60:
            mem.noter("famille_refusee", famille=fid, raison=s["erreur"] or f"{len(s['instances'])} cas seulement")
            bilan.append({"famille": fid, "statut": "code du professeur inutilisable", "detail": s["erreur"]})
            continue
        insts = s["instances"]
        n_valid = min(N_VALID, len(insts) // 3)
        try:
            for inst in insts:
                exemple(inst, f["emplacements"])
        except (dsl.Erreur, KeyError) as e:
            bilan.append({"famille": fid, "statut": "réponses illisibles", "detail": str(e)})
            continue
        modeles = [m for m in f.get("modeles", []) if not defaut_modele(m, f["emplacements"], insts)]
        refuses = [(m, defaut_modele(m, f["emplacements"], insts)) for m in f.get("modeles", []) if m not in modeles]
        if len(modeles) < 2:
            bilan.append({"famille": fid, "statut": "formulations inutilisables", "detail": refuses})
            continue
        mem.ajouter_famille(f, source)
        pool, valid = insts[:len(insts) - n_valid], insts[len(insts) - n_valid:]
        actives = mem.competences_actives()
        biblio = {}
        for k, c in actives.items():
            biblio[k] = c["programme"]
        # programmes de la bibliothèque relus en arbres (les appels entre compétences sont permis)
        arbres = {}
        for k, c in actives.items():
            try:
                arbres[k] = dsl.lire(c["programme"], [f"a{i}" for i in range(9)], set(actives))
            except dsl.Erreur:
                continue
        signatures = {}
        for k, a in arbres.items():
            ar = len(set(re.findall(r"\ba(\d)\b", actives[k]["programme"])))
            fam_k = mem.famille(k)
            ar = len(fam_k["emplacements"]) if fam_k else ar
            signatures[k] = (ar, "b" if actives[k]["type_retour"] == "b" else "n")
        resultats = {}
        for mode in ("indice", "seul", "biblio"):
            if mode == "biblio" and not signatures:
                continue
            reg = dict(REGLAGES, **mem.reglage("recette", {}))
            reg["constantes"] = constantes_apprises(mem)
            reg["ops_prioritaires"] = ops_apprises(c["programme"] for c in mem.competences_actives().values())
            r = induire(f, pool, mode, arbres, signatures, reg)
            if r["programme"] is not None:
                mauvais = S.echecs(r["programme"], [exemple(i, f["emplacements"]) for i in valid], arbres)
                r["valid"] = len(valid)
                r["echecs_valid"] = len(mauvais)
            resultats[mode] = r
        reussis = [(dsl.taille(r["programme"]), m, r) for m, r in resultats.items()
                   if r["programme"] is not None and r["echecs_valid"] == 0]
        ligne = {"famille": fid, "domaine": f.get("domaine"),
                 **{m: {"cas": r["consommes"], "cout": r["cout"], "s": r["secondes"],
                        "ok": r["programme"] is not None and r.get("echecs_valid") == 0,
                        "programme": dsl.en_texte(r["programme"], f["emplacements"]) if r["programme"] else None,
                        "trace": r["trace"][-3:]} for m, r in resultats.items()}}
        if not reussis:
            mem.noter("competence_non_acquise", famille=fid, resultats=ligne)
            ligne["statut"] = "non acquise"
            bilan.append(ligne)
            # les formulations restent connues : Mira reconnaîtra la famille et s'abstiendra
            enregistrer_perception(mem, e5, f, modeles, insts)
            continue
        reussis, ligne["epreuve"] = epreuve_elargie(f, reussis, mem, arbres)
        _, mode, r = min(reussis, key=lambda x: (x[0], x[1] != "seul"))
        typ = "b" if isinstance(exemple(valid[0], f["emplacements"])[1], bool) else "n"
        mem.ajouter_competence(fid, programme=dsl.en_texte(r["programme"]), type_retour=typ, niveau="recoupé",
                               mode=mode, exemples=r["consommes"], verifications=reg["n_verif"],
                               echecs_valid=0, valid=r["valid"], cout=r["cout"], secondes=r["secondes"])
        if resultats.get("indice", {}).get("programme") is None and f.get("indice"):
            mem.noter("indice_du_professeur_refute", famille=fid, indice=f.get("indice"), trace=resultats["indice"]["trace"])
        enregistrer_perception(mem, e5, f, modeles, insts)
        ligne["roles_loto"] = mesurer_roles(mem, f, modeles, valid, r["programme"], arbres)
        ligne["statut"] = f"acquise ({mode})"
        bilan.append(ligne)
        print(json.dumps({"famille": fid, "statut": ligne["statut"],
                          **{m: ligne[m]["cas"] for m in resultats}}, ensure_ascii=False), flush=True)
    return bilan


def enregistrer_perception(mem, e5, f, modeles, insts):
    noms = f["emplacements"]
    tous = []
    try:
        e5.lot([P.squelette(rendre(m, insts[0]["p"])[0]) for m in modeles])
    except (AttributeError, OSError):
        pass  # encodage un par un ci-dessous
    for m in modeles:
        texte, _ = rendre(m, insts[0]["p"])
        sq = P.squelette(texte)
        try:
            v = e5.vecteur(sq)
        except OSError:
            v = None
        mem.ajouter_tournure(f["id"], m, sq, v, P.lexical(texte), "professeur")
        tous += contextes_emplacements(m, noms, insts[:6])
    cents = [(centroide([c for i, c in tous if i == j]), sum(1 for i, _ in tous if i == j)) for j in range(len(noms))]
    mem.fixer_roles(f["id"], cents)


def mesurer_roles(mem, f, modeles, insts, prog, biblio):
    """Validation croisée des rôles : formulation retirée, centroïdes appris sur les autres."""
    noms = f["emplacements"]
    cas = []
    if len(modeles) < 2:
        return cas
    contextes = [contextes_emplacements(m, noms, insts[:6]) for m in modeles]
    for j, m in enumerate(modeles):
        autres = [c for k, cs in enumerate(contextes) if k != j for c in cs]
        cents = [centroide([c for i, c in autres if i == e]) for e in range(len(noms))]
        for inst in insts[6:10]:
            texte, _ = rendre(m, inst["p"])
            ctx = P.contextes(texte)
            cands = assigner(ctx, cents)
            juste = dsl.lire_valeur(inst["r"])
            vals = []
            for s_, perm in cands[:2]:
                try:
                    vals.append((s_, dsl.evaluer(prog, tuple(ctx[i][0] for i in perm), biblio)))
                except S.ERREURS:
                    vals.append((s_, None))
            if not vals:
                continue
            ok = vals[0][1] is not None and S._egal(vals[0][1], juste)
            differe = len(vals) > 1 and vals[1][1] != vals[0][1]
            ecart = vals[0][0] - vals[1][0] if len(vals) > 1 else 1e9
            cas.append([round(ecart, 4), ok, differe])
    old = mem.reglage("roles_loto", {})
    old[f["id"]] = cas
    mem.regler("roles_loto", old)
    return {"cas": len(cas), "justes": sum(1 for c in cas if c[1])}


def calibrer_roles(mem, cible=0.985):  # 0,985 x 0,985 ≈ 0,97 de bout en bout
    cas = [c for v in mem.reglage("roles_loto", {}).values() for c in v]
    meilleur = None
    for delta in (0.0, 0.1, 0.25, 0.5, 1, 1.5, 2, 3, 4, 6, 8, 12, 1e9):
        acc = [c for c in cas if not c[2] or c[0] >= delta]
        if not acc:
            continue
        prec = sum(1 for c in acc if c[1]) / len(acc)
        couv = sum(1 for c in acc if c[1]) / len(cas)
        if prec >= cible and (meilleur is None or couv > meilleur["couverture"]):
            meilleur = {"delta": delta, "precision": round(prec, 3), "couverture": round(couv, 3), "cas": len(cas)}
    if meilleur:
        mem.regler("delta_roles", meilleur["delta"])
    mem.noter("calibration_roles", **(meilleur or {"echec": "précision visée non atteinte", "cas": len(cas)}))
    return meilleur


def enrichir(chemin_formulations, mem=None, e5=None):
    """Ajoute des formulations enseignées, réapprend les rôles et remesure (pas de changement de méthode)."""
    mem = mem or Memoire()
    e5 = e5 or P.E5()
    nouvelles = json.loads(Path(chemin_formulations).read_text()).get("formulations", {})
    fams = {f: mem.famille(f) for f in mem.familles()}
    taches = [{"id": f, "code": fams[f]["code"], "graine": 77_000 + i, "n": 40} for i, f in enumerate(fams) if f in nouvelles]
    sorties = bac_a_sable.executer(taches, delai=600)
    actives = mem.competences_actives()
    noms9 = [f"a{i}" for i in range(9)]
    arbres = {}
    for k, c in actives.items():
        try:
            arbres[k] = dsl.lire(c["programme"], noms9, set(actives))
        except dsl.Erreur:
            pass
    bilan = {}
    for fid, liste in nouvelles.items():
        if fid not in fams or fid not in sorties or sorties[fid]["erreur"]:
            continue
        f, insts = fams[fid], sorties[fid]["instances"]
        anciens = [t["modele"] for t in mem.tournures(fid)]
        valides = [m for m in liste if isinstance(m, str) and not defaut_modele(m, f["emplacements"], insts)]
        modeles = list(dict.fromkeys(anciens + valides))
        enregistrer_perception(mem, e5, f, modeles, insts)
        if fid in arbres:
            mesurer_roles(mem, f, modeles, insts[10:], arbres[fid], arbres)
        bilan[fid] = {"proposees": len(liste), "retenues": len(valides), "total": len(modeles)}
    mem.noter("formulations_ajoutees", **bilan)
    return bilan


def reapprendre_roles(mem, e5=None):
    """Recalcule les statistiques de rôles de toutes les familles à partir de toutes leurs formulations."""
    e5 = e5 or P.E5()
    fams = {f: mem.famille(f) for f in mem.familles()}
    sorties = bac_a_sable.executer([{"id": f, "code": fams[f]["code"], "graine": 66_000 + i, "n": 40}
                                     for i, f in enumerate(fams)], delai=600)
    actives = mem.competences_actives()
    arbres = {}
    for k, c in actives.items():
        try:
            arbres[k] = dsl.lire(c["programme"], [f"a{i}" for i in range(9)], set(actives))
        except dsl.Erreur:
            pass
    mem.regler("roles_loto", {})
    bilan = {}
    for fid, f in fams.items():
        insts = sorties[fid]["instances"]
        if sorties[fid]["erreur"] or len(insts) < 12:
            continue
        modeles = [t["modele"] for t in mem.tournures(fid)]
        tous = []
        for m in modeles:
            tous += contextes_emplacements(m, f["emplacements"], insts[:6])
        noms = f["emplacements"]
        mem.fixer_roles(fid, [(centroide([c for i, c in tous if i == j]), sum(1 for i, _ in tous if i == j)) for j in range(len(noms))])
        if fid in arbres:
            bilan[fid] = mesurer_roles(mem, f, modeles, insts[10:], arbres[fid], arbres)
    return bilan


# --- calibration ---------------------------------------------------------------------------------

def calculer_idf(tournures):
    import math
    fams = {t["famille"] for t in tournures}
    df = Counter()
    for f in fams:
        cles = set()
        for t in tournures:
            if t["famille"] == f:
                cles |= set(t["lex"])
        df.update(cles)
    return {k: math.log(len(fams) / df[k]) for k in df}, math.log(max(len(fams), 2))


def ponderer(v, idf):
    if not idf:
        return v
    table, defaut = idf
    return {k: x * table.get(k, defaut) for k, x in v.items()}


class Routeur:
    """Reconnaissance vectorisée : E5 + lexique IDF haché (8192 dimensions), moyenne des k plus proches par famille.
    Utilisé à l'identique par la calibration et par les réponses."""
    D = 8192

    def __init__(self, tournures, idf):
        import numpy as np
        self.np = np
        self.idf = idf
        self.tours = tournures
        self.fams = sorted({t["famille"] for t in tournures})
        self.y = np.array([self.fams.index(t["famille"]) for t in tournures])
        self.E = np.array([t["e5"] if t["e5"] is not None else [0.0] * 384 for t in tournures], dtype=np.float32)
        self._h = {}
        self.L = np.stack([self.lex(t["lex"]) for t in tournures]) if tournures else np.zeros((0, self.D), np.float32)

    def lex(self, v):
        import hashlib
        x = self.np.zeros(self.D, dtype=self.np.float32)
        for k, val in ponderer(v, self.idf).items():
            h = self._h.get(k)
            if h is None:
                h = self._h[k] = int.from_bytes(hashlib.blake2s(k.encode(), digest_size=4).digest(), "little") % self.D
            x[h] += val
        n = self.np.linalg.norm(x)
        return x / n if n else x

    def similarites(self, q_e5, q_lexvec, w):
        s = (1 - w) * (self.L @ q_lexvec)
        if w and q_e5 is not None:
            s = s + w * (self.E @ self.np.asarray(q_e5, dtype=self.np.float32))
        return s

    def agreger(self, sims, k=3, masque=None):
        np = self.np
        out = []
        for i, f in enumerate(self.fams):
            sel = self.y == i
            if masque is not None:
                sel = sel & ~masque
            v = sims[sel]
            if not len(v):
                continue
            kk = min(k, len(v))
            out.append((float(np.partition(v, -kk)[-kk:].mean()), f))
        return sorted(out, reverse=True)


def adequation(ctx, stats):
    """Accord entre les contextes des nombres et les rôles attendus (cosinus moyen, meilleure affectation)."""
    if not stats or len(ctx) < len(stats):
        return 0.0
    sc = [[P.cosinus(c[3], st) for st in stats] for c in ctx]
    return max(sum(sc[pm[j]][j] for j in range(len(stats))) / len(stats)
               for pm in itertools.permutations(range(len(ctx)), len(stats)))


def _sans(stats, retirer, fois=6):
    out = []
    for st, c in zip(stats, retirer):
        d = dict(st)
        for k, v in c.items():
            d[k] = d.get(k, 0) - fois * v
            if d[k] <= 1e-9:
                d.pop(k)
        out.append(d)
    return out


PART_INCONNUES = 0.25  # part supposée de questions hors compétences (choix déclaré, pas mesuré)


def calibrer(mem, cible=0.985, part_inconnues=PART_INCONNUES):  # voir calibrer_roles
    """Validation croisée : formulation retirée (positifs) et famille retirée (négatifs).
    Règle : accepter si score >= tau, marge >= mu et adéquation des rôles >= phi."""
    import numpy as np
    tours = mem.tournures()
    idf = calculer_idf(tours)
    for t in tours:
        t["lexi"] = ponderer(t["lex"], idf)
    mem.regler("idf", [idf[0], idf[1]])
    roles = {f: mem.roles(f) for f in {t["famille"] for t in tours}}
    fams = {f: mem.famille(f) for f in roles}
    # contextes de chaque formulation (valeurs factices) et ce qu'elle a apporté aux rôles de sa famille
    for t in tours:
        noms = fams[t["famille"]]["emplacements"]
        texte, spans = rendre(t["modele"], {s: 11 + 7 * i for i, s in enumerate(noms)})
        t["ctx"] = P.contextes(texte)
        par_debut = {d: c for v, d, f_, c in t["ctx"]}
        t["apport"] = [par_debut.get(spans[s][0], {}) for s in noms]
    par_fam = Counter(t["famille"] for t in tours)
    meilleur = None
    exactitudes = {}
    R = Routeur(tours, idf)
    SE = R.E @ R.E.T
    SL = R.L @ R.L.T
    modeles = np.array([t["famille"] + "\x00" + t["modele"] for t in tours])
    for w in (0.5, 0.75, 1.0):
        pos, neg = [], []
        par_famille = {}
        S_ = w * SE + (1 - w) * SL
        for i, t in enumerate(tours):
            if par_fam[t["famille"]] >= 2:
                masque = modeles == modeles[i]
                sc = R.agreger(S_[i], masque=masque)
                f0 = sc[0][1]
                st = _sans(roles[f0], t["apport"]) if f0 == t["famille"] else roles[f0]
                pos.append((sc[0][0], sc[0][0] - (sc[1][0] if len(sc) > 1 else 0), f0 == t["famille"], adequation(t["ctx"], st)))
                par_famille.setdefault(t["famille"], []).append(f0 == t["famille"])
            sc = R.agreger(S_[i], masque=R.y == R.y[i])
            if sc:
                neg.append((sc[0][0], sc[0][0] - (sc[1][0] if len(sc) > 1 else 0), False, adequation(t["ctx"], roles[sc[0][1]])))
        P_ = np.array([p[:2] + (p[3],) for p in pos]); Pok = np.array([p[2] for p in pos])
        N_ = np.array([q[:2] + (q[3],) for q in neg])
        exact = float(Pok.mean())
        exactitudes[w] = {f: round(sum(v) / len(v), 3) for f, v in par_famille.items()}
        for tau in np.unique(np.round(P_[:, 0], 2)):
            for mu in (0.0, 0.02, 0.04, 0.06, 0.1):
                for phi in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
                    ap = (P_[:, 0] >= tau) & (P_[:, 1] >= mu) & (P_[:, 2] >= phi)
                    an = (N_[:, 0] >= tau) & (N_[:, 1] >= mu) & (N_[:, 2] >= phi)
                    bons = (ap & Pok).sum()
                    total = (1 - part_inconnues) * ap.mean() + part_inconnues * an.mean()
                    if not total:
                        continue
                    prec = (1 - part_inconnues) * bons / len(pos) / total
                    couv = bons / len(pos)
                    if prec >= cible and (meilleur is None or couv > meilleur["couverture"]):
                        meilleur = {"w": w, "tau": float(tau), "mu": mu, "phi": phi, "k": 3, "precision": round(float(prec), 3),
                                    "couverture": round(float(couv), 3), "exactitude_top1": round(exact, 3),
                                    "positifs": len(pos), "negatifs": len(neg), "part_inconnues_supposee": part_inconnues}
    if meilleur:
        mem.regler("routage", meilleur)
        mem.regler("exactitude_par_famille", exactitudes[meilleur["w"]])
    mem.noter("calibration_routage", **(meilleur or {"echec": "aucun réglage n'atteint la précision visée"}))
    return meilleur


if __name__ == "__main__":
    if sys.argv[1] == "programme":
        b = apprendre_programme(sys.argv[2])
        sortie = Path(sys.argv[3]) if len(sys.argv) > 3 else None
        if sortie:
            sortie.write_text(json.dumps(b, ensure_ascii=False, indent=1))
        print(json.dumps(calibrer(Memoire()), ensure_ascii=False))
        print(json.dumps(calibrer_roles(Memoire()), ensure_ascii=False))
    elif sys.argv[1] == "enrichir":
        print(json.dumps(enrichir(sys.argv[2]), ensure_ascii=False))
        print(json.dumps(calibrer(Memoire()), ensure_ascii=False))
        print(json.dumps(calibrer_roles(Memoire()), ensure_ascii=False))
    elif sys.argv[1] == "roles":
        print(json.dumps(reapprendre_roles(Memoire()), ensure_ascii=False))
        print(json.dumps(calibrer_roles(Memoire()), ensure_ascii=False))
    elif sys.argv[1] == "calibrer":
        print(json.dumps(calibrer(Memoire()), ensure_ascii=False))
