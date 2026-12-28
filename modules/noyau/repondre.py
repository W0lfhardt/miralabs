"""Réponse du noyau à une question, SANS professeur ni LLM.

Étapes : nombres et squelette -> famille reconnue (E5 + lexique, seuils calibrés) -> rôle de chaque nombre
(contextes appris) -> exécution de la compétence -> réponse avec justification, ou abstention motivée.
"""
import sys

if "professeur" in sys.modules:
    raise RuntimeError("le professeur ne doit pas être chargé pour répondre")

import os
import re
from pathlib import Path
import dsl, perception as P

REFERENCE = re.compile(r"\b(ce|cet|cette|le|la|ce même)\s+(nombre|résultat|resultat|valeur|quantité|quantite|"
                       r"entier|total|montant|nombre obtenu|résultat obtenu|valeur obtenue)\b", re.I)
import composer
from apprendre import adequation, assigner, Routeur
from memoire import Memoire
from synthese import ERREURS

DELTA_ROLES = 0.05


_plat = P.plat


MAX_TEXTE = 1500  # au-delà, ce n'est plus un énoncé

mots_contenu = P.mots_contenu  # partagé par les domaines (perception.py)


# Mots de demande, sans effet sur le type de question.
DEMANDE = frozenset("""quel quelle quels quelles est sont que vaut vaux valent calcule calculer calculez donne donner donnez
    trouve trouver trouvez determine determiner determinez cherche chercher le la les l un une de du des d et a au aux en pour
    entre valeur nombre nombres entier entiers exact exacte resultat moi combien""".split())


def cle_directe(squelette):
    """Ce qui reste d'un squelette sans les mots de demande. Deux textes de même clé posent la même question."""
    mots = re.findall(r"[^\W_]+|[-+*/=^%<>²³]", _plat(squelette))
    cle = tuple(m for m in mots if m not in DEMANDE)
    return cle if any(m != "n" for m in cle) else None


TRANSFORME, transformations = P.TRANSFORME, P.transformations


def nb_donnees(squelette):
    """Nombre de données d'une question : les N du squelette (même calcul que setfit_eval.nb_donnees)."""
    return len(re.findall(r"\bN\b", squelette))
ACCENTS = {"carre": "carré", "moitie": "moitié", "oppose": "opposé"}


def score_corrige(score, fid, routage):
    """Score corrigé de l'échelle propre à la famille : même calcul que setfit_eval.score_corrige (vérifié par
    test_repondre) ; les seuils du routage ont été choisis sur ce score."""
    ref = routage.get("echelle_ref", 0)
    return score - routage.get("alpha", 0) * (routage.get("echelle", {}).get(fid, ref) - ref)


class Noyau:
    def __init__(self, mem=None, e5=None):
        self.mem = mem or Memoire()
        self.e5 = e5 or P.E5()
        self.tours = self.mem.tournures()
        self.comp = self.mem.competences_actives()
        self.routage = self.mem.reglage("routage")
        idf = self.mem.reglage("idf")
        self.idf = (idf[0], idf[1]) if idf else None
        self.routeur = Routeur(self.tours, self.idf) if self.tours else None
        self._roles, self._composeur = {}, None
        self.validees = (self.routage or {}).get("familles")  # familles vues par la validation de l'encodeur en service
        self.vocabulaire = {}
        for t in self.tours:
            self.vocabulaire.setdefault(t["famille"], set()).update(mots_contenu(t["squelette"]))
        self.nb_vus = {}  # nombres de données vus dans les formulations de chaque famille
        for t in self.tours:
            self.nb_vus.setdefault(t["famille"], set()).add(nb_donnees(t["squelette"] or ""))
        self.directes = {}
        for t in self.tours:
            self.directes.setdefault(cle_directe(P.squelette(re.sub(r"\{\w+\}", "7", t["modele"]))), set()).add(t["famille"])
        self.directes.pop(None, None)
        self.constantes = {}  # nombres écrits dans les formulations (« de 1 à n », « 1 modulo n ») : seuls admis sans emploi
        for t in self.tours:
            self.constantes.setdefault(t["famille"], set()).update(
                c[0] for c in P.contextes(re.sub(r"\{\w+\}", " ", t["modele"])))
        self.transfo = {}
        for t in self.tours:
            self.transfo.setdefault(t["famille"], set()).update(transformations(t["modele"]))
        dem = {}
        for t in self.tours:
            dem.setdefault(t["famille"], []).append(composer.demandes(t["modele"]))
        self.max_demandes = {f: max(1, sorted(v)[int(0.8 * (len(v) - 1))]) for f, v in dem.items()}
        self.delta = self.mem.reglage("delta_roles", DELTA_ROLES)
        actives = set(self.comp)
        noms = [f"a{i}" for i in range(9)]
        self.arbres = {}
        for f, c in self.comp.items():
            try:
                self.arbres[f] = dsl.lire(c["programme"], noms, actives)
            except dsl.Erreur:
                pass

    def validee(self, fid):
        """Une famille toute neuve attend la validation de l'encodeur : ses seuils de confiance n'existent pas encore."""
        return self.validees is None or fid in self.validees

    def mem_roles(self, fid):
        if fid not in self._roles:
            self._roles[fid] = self.mem.roles(fid)
        return self._roles[fid]

    def composeur(self):
        if self._composeur is None:
            self._composeur = composer.Composeur(self)
        return self._composeur

    def repondre(self, question):
        """Voie simple (une étape) : famille par l'encodeur et le lexique (seuils tau/mu calibrés), affectation des
        nombres aux rôles, évaluation de la compétence. S'abstient avec sa raison dès qu'un maillon n'est pas sûr.
        """
        r = {"question": question, "reponse": None, "abstention": None}
        ctx = P.contextes(question)
        if not ctx:
            r["abstention"] = "aucune donnée numérique : hors de mes compétences actuelles"
            return r
        if not self.routage:
            r["abstention"] = "routage non calibré"
            return r
        w, tau, mu = self.routage["w"], self.routage["tau"], self.routage["mu"]
        sq = P.squelette(question)
        try:
            q_e5 = self.e5.vecteur(sq) if w else None
        except OSError:
            r["abstention"] = "encodeur E5 indisponible"
            return r
        sc = self.routeur.agreger(self.routeur.similarites(q_e5, self.routeur.lex(P.lexical(question)), w),
                                  k=self.routage.get("k", 3)) if self.routeur else []
        if not sc:
            r["abstention"] = "aucune famille connue"
            return r
        score, fid = sc[0]
        marge = score - (sc[1][0] if len(sc) > 1 else 0)
        r.update(famille=fid, score=round(score, 3), marge=round(marge, 3))
        directe = self.directes.get(cle_directe(sq)) == {fid}  # mêmes mots qu'une formulation apprise, d'une seule famille
        neufs = len(mots_contenu(sq) - self.vocabulaire.get(fid, set()))
        tau_neuf = self.routage.get("tau_neuf") or 0  # mots jamais vus dans la famille : score plus haut exigé
        # score corrigé de l'échelle propre à la famille (même calcul que setfit_eval.score_corrige, seuils choisis dessus)
        s_c = score_corrige(score, fid, self.routage)
        if s_c != score:
            r["score_corrige"] = round(s_c, 3)
        doute = None  # sous les seuils sûrs mais au-dessus des seuils de réserve : la réponse sera une hypothèse
        if (s_c < tau or marge < mu or neufs > self.routage.get("neufs", 99) or neufs and s_c < tau_neuf) and not directe:
            doute = f"je ne reconnais pas ce type de question avec assez de certitude (score {score:.2f}, marge {marge:.2f})"
            x = self.routage.get("reserve")
            if not x or s_c < x["tau"] or marge < x["mu"] or neufs > x["neufs"] or neufs and s_c < x["tau_neuf"]:
                r["abstention"] = doute
                return r
        if nb_donnees(sq) not in self.nb_vus.get(fid, ()):
            r["abstention"] = "la question n'a pas le nombre de données habituel de ce type de question"
            return r
        if not self.validee(fid):
            doute = "je viens d'apprendre ce type de question, je dois encore vérifier que je le reconnais bien"
            if not self.routage.get("reserve"):
                r["abstention"] = doute
                return r
        ajout = transformations(question) - self.transfo.get(fid, set())
        if ajout:
            r["abstention"] = f"la question demande en plus une opération ({', '.join(ACCENTS.get(x, x) for x in sorted(ajout))}) que cette méthode ne fait pas"
            return r
        if not directe and composer.demandes(question) > self.max_demandes.get(fid, 1) and composer.RAPPEL.search(question):
            r["abstention"] = "la question demande plusieurs choses et cette méthode n'en donne qu'une"
            return r
        fam = self.mem.famille(fid)
        adeq = adequation(ctx, self.mem.roles(fid))
        r["adequation"] = round(adeq, 3)
        if adeq < self.routage.get("phi", 0):
            r["abstention"] = f"les données ne ressemblent pas à celles de « {fam['description']} »"
            return r
        if fid not in self.arbres:
            r["abstention"] = f"je reconnais « {fam['description']} » mais je n'ai pas encore acquis la méthode"
            return r
        cents = self.mem.roles(fid)
        cands = assigner(ctx, cents)
        if not cands:
            r["abstention"] = "il manque des données dans la question"
            return r
        if any(ctx[i][0] not in self.constantes.get(fid, ()) for i in range(len(ctx)) if i not in cands[0][1]):
            r["abstention"] = "la question donne plus de nombres que cette méthode n'en utilise"
            return r
        reponses = []
        for s, perm in cands[:2]:
            args = tuple(ctx[i][0] for i in perm)
            try:
                reponses.append((s, perm, dsl.evaluer(self.arbres[fid], args, self.arbres)))
            except ERREURS:
                reponses.append((s, perm, None))
        s0, perm0, v0 = reponses[0]
        if v0 is None:
            r["abstention"] = "la méthode ne s'applique pas à ces valeurs"
            return r
        if len(reponses) > 1 and reponses[1][2] != v0 and s0 - reponses[1][0] < self.delta:
            r["abstention"] = "je ne sais pas avec certitude quel nombre joue quel rôle"
            return r
        c = self.comp[fid]
        noms = fam["emplacements"]
        # une hypothèse n'est jamais dans « reponse » : mails, examens et composition ne voient que les réponses sûres
        r.update({"hypothese" if doute else "reponse": dsl.valeur_texte(v0)}, abstention=doute, niveau=c["niveau"], utilises=len(perm0), donnees=len(ctx),
                 justification=f"{fam['description']} ; méthode {dsl.en_texte(self.arbres[fid], noms)} avec "
                               + ", ".join(f"{n} = {dsl.valeur_texte(ctx[i][0])}" for n, i in zip(noms, perm0))
                               + f" ; compétence {c['niveau']} sur {c['valid']} cas neufs")
        return r


PAUSE = Path(__file__).resolve().parent / "hote" / "COMPOSITION_EN_PAUSE"  # posé par controler.sh (hôte seul, hote.py)


def resoudre(noyau, question):
    """D'abord les domaines inscrits (domaines.py : échecs, programmation…), sinon question simple de calcul, sinon
    problème à étapes (composer.py, au moins deux étapes). Une question simple refusée par la voie normale ne peut pas
    revenir par le résolveur composé."""
    import domaines
    _, module = domaines.pour(question)
    if module is not None:
        return dict(module.repondre(question), etapes=[])
    return resoudre_calcul(noyau, question)


def resoudre_calcul(noyau, question):
    """Domaine calcul : question simple, sinon problème à étapes (composer.py, au moins deux étapes)."""
    direct = noyau.repondre(question)
    if direct["reponse"] is not None:
        return dict(direct, etapes=[])
    if len(P.contextes(question)) < 2 or len(question) > MAX_TEXTE or (PAUSE.exists() and not os.environ.get("MIRA_CONTROLE")):
        return dict(direct, etapes=[])
    try:
        compose = noyau.composeur().resoudre(question)
    except OSError:
        return dict(direct, etapes=[], abstention="encodeur E5 indisponible")
    if compose["reponse"] is not None and len(compose["etapes"]) >= 2:
        return compose
    motif = compose["abstention"] if len(compose.get("familles_lues", [])) >= 2 else direct["abstention"]
    garde = {k: direct[k] for k in ("hypothese", "justification", "famille") if direct.get("hypothese") and motif == direct["abstention"]}
    return {"question": question, "reponse": None, "etapes": [], "abstention": motif, **garde}


if __name__ == "__main__":
    n = Noyau()
    for q in sys.argv[1:]:
        print(resoudre(n, q))
