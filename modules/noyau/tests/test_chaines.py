"""Tests de chaines.py : prototype d'induction de transformations de chaînes à partir d'exemples seuls.

Domaine absent du noyau (le DSL rejette les chaînes) : la voie générique doit induire un programme,
le valider sur des cas tenus à part, et s'abstenir quand la validation ne suffit pas.
"""
import random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import chaines


def test_evaluer_briques():
    assert chaines.evaluer(("maj", ("arg",)), "abC") == "ABC"
    assert chaines.evaluer(("morceau", ("arg",), " ", -1), "Jean Dupont") == "Dupont"
    assert chaines.evaluer(("apres", ("arg",), "@"), "a@b.fr") == "b.fr"
    assert chaines.evaluer(("concat", ("cst", "["), ("arg",)), "mot") == "[mot"
    assert chaines.evaluer(("remplace", ("min", ("arg",)), " ", "-"), "Le Chat") == "le-chat"
    # lieur sur les mots (jalon 2) : programme-mot appliqué à chaque mot, jointure au recollement
    init = ("par_mots", ("arg",), ("concat", ("maj", ("prefixe", ("arg",), 1)), ("cst", ".")), " ")
    assert chaines.evaluer(init, "Jean Dupont") == "J. D."
    assert chaines.evaluer(("par_mots", ("arg",), ("cap", ("arg",)), " "), "le petit chat") == "Le Petit Chat"
    assert chaines.taille(init) == 7
    assert chaines.en_texte(init) == "(par_mots s (concat (maj (prefixe s 1)) '.') ' ')"
    for prog, x in ((("morceau", ("arg",), "@", 1), "sans arobase"),
                    (("prefixe", ("arg",), 8), "court")):
        try:
            chaines.evaluer(prog, x)
        except chaines.ErreurChaine:
            pass
        else:
            raise AssertionError(f"{prog} sur {x!r} devait lever ErreurChaine")


def _pool(fonction, generateur, graine, n):
    rng = random.Random(graine)
    vus, out = set(), []
    essais = 0
    while len(out) < n and essais < n * 50:
        essais += 1
        x = generateur(rng)
        if x not in vus:
            vus.add(x)
            out.append((x, fonction(x)))
    return out


NOMS = [("Jean Dupont"), ("Marie Martin"), ("Lucas Bernard"), ("Emma Dubois"), ("Hugo Moreau"),
        ("Léa Laurent"), ("Louis Simon"), ("Jade Michel"), ("Nathan Roux"), ("Chloé David")]


def test_synthese_trouve_les_simples():
    ex = [("abc", "ABC"), ("de", "DE"), ("f g", "F G")]
    r = chaines.synthetiser(ex)
    assert r["programme"] is not None and chaines.evaluer(r["programme"], "xy") == "XY"
    ex = [(n, n.split(" ")[0]) for n in NOMS[:4]]
    r = chaines.synthetiser(ex)
    assert r["programme"] is not None
    assert chaines.evaluer(r["programme"], "Karim Bonnet") == "Karim"


def test_induire_acquiert_et_generalise():
    f = lambda s: s.rsplit("@", 1)[1]
    gen = lambda r: f"{r.choice(['jean', 'marie', 'lucas'])}.{r.choice(['dupont', 'martin'])}@{r.choice(['ex.fr', 'mail.be', 'poste.net'])}"
    appr = _pool(f, gen, 42, 40)
    valid = _pool(f, gen, 43, 60)
    r = chaines.induire(appr, valid)
    assert not r["abstention"], r["raison"]
    assert chaines.evaluer(r["programme"], "inconnu@nouveau.org") == "nouveau.org"
    assert r["exactitude_validation"] == 1.0


def test_induire_cegis_corrige_par_contre_exemple():
    # cible : tout ce qui suit le PREMIER espace. Sur des noms à deux mots, « morceau n°2 » convient ;
    # un nom à trois mots, dans le réservoir, doit le réfuter et forcer « apres ».
    f = lambda s: s.split(" ", 1)[1]
    deux = [("Jean Dupont", "Dupont"), ("Marie Martin", "Martin"), ("Lucas Bernard", "Bernard"),
            ("Emma Dubois", "Dubois")]
    trois = [("Jean Petit Dupont", "Petit Dupont"), ("Marie Anne Martin", "Anne Martin")]
    valid = [("Hugo Grand Moreau", "Grand Moreau"), ("Léa Laurent", "Laurent")]
    r = chaines.induire(deux + trois, valid)
    assert not r["abstention"], r["raison"]
    assert chaines.evaluer(r["programme"], "A B C") == "B C"
    assert r["consommes"] > 4, "le contre-exemple a dû être consommé"


def test_induire_s_abstient_hors_langage():
    # lettres triées alphabétiquement : aucune brique ne trie -> abstention, pas de programme
    # faux accepté. (Les initiales, hors langage au jalon 1, sont acquises depuis le lieur —
    # voir test_induire_acquiert_initiales_et_titre_mots.)
    f = lambda s: "".join(sorted(s))
    appr = _pool(f, lambda r: r.choice(NOMS), 7, 30)
    valid = _pool(f, lambda r: r.choice(NOMS), 8, 30)
    r = chaines.induire(appr, valid, taille_max=6, budget=120_000)
    assert r["abstention"], "aucun programme ne doit être accepté pour le tri de lettres"
    assert r["programme"] is None


def test_induire_acquiert_initiales_et_titre_mots():
    # Jalon 2, deuxième volet : les deux tâches en abstention au jalon 1 deviennent acquises
    # grâce au lieur « par_mots », et généralisent sur des noms jamais vus.
    f = lambda s: " ".join(m[0].upper() + "." for m in s.split(" ") if m)
    appr = _pool(f, lambda r: r.choice(NOMS), 21, 40)
    valid = _pool(f, lambda r: r.choice(NOMS), 22, 40)
    r = chaines.induire(appr, valid)
    assert not r["abstention"], r["raison"]
    assert "par_mots" in chaines.en_texte(r["programme"]), chaines.en_texte(r["programme"])
    assert chaines.evaluer(r["programme"], "Karim Bonnet") == "K. B."
    assert r["exactitude_validation"] == 1.0
    g = lambda s: " ".join(m[:1].upper() + m[1:] for m in s.split(" "))
    phrases = ["le petit chat", "soleil levant", "la rivière bleue", "un jardin secret",
               "grande montagne", "le vent froid", "maison en pierre", "le lac calme"]
    appr2 = _pool(g, lambda r: r.choice(phrases), 23, 30)
    valid2 = _pool(g, lambda r: r.choice(phrases), 24, 30)
    r2 = chaines.induire(appr2, valid2)
    assert not r2["abstention"], r2["raison"]
    assert chaines.evaluer(r2["programme"], "petit matin clair") == "Petit Matin Clair"


def test_induire_reverifie_les_cas_consommes():
    # Régression (revue PR #262) : un cas consommé qu'un premier candidat a réussi doit être
    # REVÉRIFIÉ contre le candidat suivant. Cible : retirer les « x ». Premier candidat plausible
    # sur a,b,c,d : l'identité ; il réussit « bb », échoue sur « xy » (contre-exemple). Le candidat
    # suivant, (suffixe s 1), est cohérent avec les exemples de synthèse ET avec la validation
    # (« xq » -> « q ») mais contredit « bb » déjà consommé : sans revérification, il était accepté.
    f = lambda s: s.replace("x", "")
    appr = [("a", "a"), ("b", "b"), ("c", "c"), ("d", "d"), ("bb", "bb"), ("xy", "y")]
    valid = [("xq", "q")]
    r = chaines.induire(appr, valid)
    assert not r["abstention"], r["raison"]
    assert chaines.echecs(r["programme"], appr) == []
    assert chaines.evaluer(r["programme"], "bb") == "bb"
    assert chaines.evaluer(r["programme"], "xbx") == "b"


def test_synthese_decomposition_reste_dans_le_palier():
    # Régression (revue PR #262) : un candidat de décomposition plus grand que le palier courant
    # est gardé EN ATTENTE, pas rendu tout de suite : l'énumération des tailles inférieures doit
    # pouvoir trouver plus petit d'abord. Ici un programme de taille 3 existe ; le concat de
    # taille 4 que la décomposition voit dès le palier 3 ne doit pas le court-circuiter.
    ex = [("A@", "A-"), ("B@", "B-"), ("A. .B@", "A..B-")]
    r = chaines.synthetiser(ex)
    assert r["programme"] is not None
    assert chaines.taille(r["programme"]) == 3, chaines.en_texte(r["programme"])
    assert chaines.echecs(r["programme"], ex) == []
    r2 = chaines.induire(ex, [("A@B ", "A-B")], n_init=3)
    assert not r2["abstention"], r2["raison"]


def test_induire_rejette_les_sorties_hors_langue():
    # Régression (revue PR #262) : les candidats issus de la décomposition passent par evaluer,
    # garde MAX_LONG comprise. Ici les sorties font 402 caractères (> 400) : (concat s s) les
    # « reproduit » vectoriellement mais evaluer le lève en ErreurChaine — abstention, pas
    # acquisition d'un programme incapable de reproduire ses propres exemples.
    appr = [(c * 201, c * 402) for c in "abcd"]
    r = chaines.induire(appr, [("ef", "efef")], taille_max=5)
    assert r["abstention"], "un programme hors langue ne doit pas être accepté"
    assert r["programme"] is None


def test_synthese_epuise_par_fermeture():
    # Petit espace énumérable jusqu'au bout : « epuise » doit valoir True (preuve par fermeture),
    # alors qu'un budget minuscule coupe la recherche (« epuise » False).
    r = chaines.synthetiser([("a", "b")], taille_max=2)
    assert r["programme"] is None and r["epuise"] is True
    ex = [(n, n.upper()) for n in NOMS]
    r = chaines.synthetiser(ex, budget=10)
    assert r["programme"] is None and r["epuise"] is False


def test_abstention_adaptative_peu_chere():
    # Jalon 2 : une tâche hors langage (tri de lettres) doit abstenir pour une fraction du coût
    # historique (45 synthèses pleines, 27 M d'évaluations) : budget décroissant + arrêt sans
    # progrès du langage.
    f = lambda s: "".join(sorted(s))
    appr = _pool(f, lambda r: r.choice(NOMS), 7, 30)
    valid = _pool(f, lambda r: r.choice(NOMS), 8, 30)
    r = chaines.induire(appr, valid, taille_max=6, budget=120_000)
    assert r["abstention"] and r["programme"] is None
    assert r["tours"] <= 8, r["tours"]
    assert r["cout"] < 400_000, r["cout"]


def test_journal_des_issues():
    # Jalon 2 : chaque induction journalise son issue et son coût via le callable « journal ».
    evenements = []
    f = lambda s: s.upper()
    appr = _pool(f, lambda r: r.choice(NOMS), 11, 20)
    valid = _pool(f, lambda r: r.choice(NOMS), 12, 20)
    r = chaines.induire(appr, valid, journal=evenements.append)
    assert not r["abstention"]
    assert len(evenements) == 1 and evenements[0]["type"] == "acquisition"
    assert evenements[0]["cout"] == r["cout"] and evenements[0]["programme"] == r["texte"]
    evenements2 = []
    g = lambda s: " ".join(m[0].upper() + "." for m in s.split(" "))
    appr2 = _pool(g, lambda r: r.choice(NOMS), 13, 20)
    r2 = chaines.induire(appr2, valid, taille_max=5, budget=60_000, journal=evenements2.append)
    assert r2["abstention"]
    assert len(evenements2) == 1 and evenements2[0]["type"] == "abstention"
    assert evenements2[0]["cout"] == r2["cout"]


def test_determinisme():
    ex = [(n, n.upper()) for n in NOMS[:5]]
    a = chaines.synthetiser(ex)
    b = chaines.synthetiser(ex)
    assert a["programme"] == b["programme"]



def test_induire_porte_rejette_un_candidat_faux():
    # cible : après le DERNIER « @ ». Le réservoir d'apprentissage ne contient que des adresses à un
    # seul « @ » : « après le premier » y est cohérent partout, la synthèse le retient — la porte de
    # validation, qui contient des adresses à deux « @ », doit le rejeter et Mira s'abstient.
    f = lambda s: s.rsplit("@", 1)[1]
    simples = [("jean@ex.fr", "ex.fr"), ("marie@mail.be", "mail.be"), ("lucas@poste.net", "poste.net"),
               ("emma@courriel.be", "courriel.be")]
    appr = simples + [("hugo@ex.fr", "ex.fr"), ("lea@mail.be", "mail.be")]
    valid = [("a@b@ex.fr", "ex.fr"), ("x@y@poste.net", "poste.net"), ("jean@ex.fr", "ex.fr")]
    r = chaines.induire(appr, valid)
    assert r["abstention"], "la porte doit rejeter le candidat faux"
    assert "validation" in r["raison"]
    assert r["exactitude_validation"] < 1.0
    assert r["candidat"] is not None, "le candidat rejeté est rapporté pour mesure"

if __name__ == "__main__":
    test_evaluer_briques()
    test_synthese_trouve_les_simples()
    test_induire_acquiert_et_generalise()
    test_induire_cegis_corrige_par_contre_exemple()
    test_induire_s_abstient_hors_langage()
    test_induire_acquiert_initiales_et_titre_mots()
    test_induire_porte_rejette_un_candidat_faux()
    test_induire_reverifie_les_cas_consommes()
    test_synthese_decomposition_reste_dans_le_palier()
    test_induire_rejette_les_sorties_hors_langue()
    test_synthese_epuise_par_fermeture()
    test_abstention_adaptative_peu_chere()
    test_journal_des_issues()
    print("test_chaines : OK")
