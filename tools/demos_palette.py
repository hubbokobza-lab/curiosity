# -*- coding: utf-8 -*-
"""Démonstrations animées de la palette : fabrique rhino/palette/demos/<clé>-clair.png, <clé>-sombre.png et <clé>.txt, sans ouvrir Rhino.

    python3 -B tools/demos_palette.py                      toutes les démonstrations
    python3 -B tools/demos_palette.py garde-corps          celle-là
    … --rapide           deux étapes au lieu de vingt, pour régler une démonstration (avec --sortie)
    … --sortie DOSSIER   ailleurs que dans rhino/palette/demos ;  … --garder DOSSIER   garde la géométrie calculée, et la reprend si elle y est

L'histoire est toujours la même : une courbe tracée, l'objet posé dessus, un point de la courbe qu'on tire, l'objet refait,
puis d'autres types du même outil sur la même courbe (« Changer de type… »). La géométrie
est celle du produit : l'outil est posé par curiosity.poser sur chaque étape de la courbe (tools/hors_rhino/demos.py, vrai
RhinoCommon). Ici, on la projette et on la dessine : une planche d'images de l'objet par thème, clair et
sombre, à deux pixels par point. La courbe, ses points et le curseur sont dessinés par la carte (plugin/PaletteDemo.cs)
d'après le fichier .txt.

Il faut Rhino 9 (Mac) et un Python avec numpy : celui de Blender, ou celui que donne CURIOSITY_NUMPY."""
import glob
import json
import math
import multiprocessing
import os
import struct
import subprocess
import sys
import tempfile
import zlib

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
SORTIE = os.path.join(RACINE, "rhino", "palette", "demos")
L, H = 320, 200                 # taille de l'image dans la carte, en points
NET, FIN = 2, 3                 # pixels par point ; sous-pixels par pixel
ETAPES = 20                     # poses de l'outil pendant qu'on tire le point (la première est l'état de départ)
FILS = 5
COLONNES = 4

# Réglages : ceux de l'outil, sauf quand on n'y verrait rien (tools/test_demos.py en donne la liste). Pieds : une table, à 18 cm ils ne se voient pas.
# Mur-rideau : trois rangs, pour lire la surface. Végétation : des arbres espacés. Coussins : d'origine, l'outil cache la forme
# de départ ; la carte la montre quand même, pour qu'on voie d'où vient le coussin.
# clé du bouton : outil et réglages (curiosity.poser) ; types montrés à la fin [(outil, nom affiché, ses réglages s'ils changent)] ;
# forme de la courbe (tools/hors_rhino/demos.py, entree ; « spline » si rien n'est dit) et ses points de passage, en mètres ; point qu'on tire et
# de combien ; regard (tour et hauteur, en degrés). Au besoin : titre (phrase des types, « Changer de type » sinon), plein (1 : la surface tracée est
# teintée), puis (second geste : autre point, son déplacement), dessus (1 : courbe dessinée par-dessus l'objet), traits (False : sans arêtes, pour un feuillage ;
# "souder" : sans trait entre les morceaux d'un même volume), poses (moins de vingt étapes), suit (1 : l'objet
# est posé sur la première courbe, puis la suit par le lien de l'outil, au lieu d'être posé à neuf à chaque étape : les plantes d'un semis restent en place ; 2 : les types de la fin
# aussi, quand l'outil garde ce qui a suivi : les appareils d'une cuisine), seul (1 : la courbe et ses points s'effacent quand le type change), paliers
# (l'objet n'est refait que tant de fois pendant qu'on tire), lisse (1 : ombre fondue sur les pièces courbes) et tons (transparences, pas des clartés) pour alléger.
# Profil et céramiques se posent en un point : forme « point », sans « points ». La courbe est le demi-profil de la pièce, les points sont ceux qu'on tire dans
# la fenêtre d'options, et le geste est celui de la fenêtre (profils, ci-dessous) : « de » est le déplacement du point, en rayon et en hauteur. Balustre : en pierre,
# plus trapu que le modèle en bois, qui ferait neuf points de large.
TRAPU = {"hauteur": 0.7, "section": 0.17}
LE_LONG = "emprise:luminaires_ligne"
SEMIS = lambda arbre, arbuste, bas: dict(densite=0.075, distance=1.6, marge=0.4, var_taille=0.25, variantes=2,    # trois hauteurs, mêlées
                                         coches=[["gdl:gen:" + n, p] for n, p in ((arbre, 1.0), (arbuste, 1.0), (bas, 1.6))])
RECT = lambda a, b, z=0: [(0, 0, z), (a, 0, z), (a, b, z), (0, b, z)]
AGRANDI = lambda x, y: dict(tire=2, de={1: (x, 0, 0), 2: (x, y, 0), 3: (0, y, 0)})          # le coin tiré, ses deux voisins suivent
DEMOS = {
    "garde-corps": dict(outil="garde-corps:Barreaux", reglages={},
                        types=[("garde-corps:Panneaux", "Panneaux"), ("garde-corps:Lisses", "Lisses"), ("garde-corps:Fonte", "Fonte")],
                        points=[(0, 0, 0), (1.25, -0.55, 0), (2.7, 0.35, 0), (4.0, -0.25, 0)], tire=1, de=(0.1, -1.0, 0),
                        regard=(-18, 32)),
    "mur-rideau": dict(outil="mur-rideau:Mur-rideau", reglages={"hauteurs": "1400"}, forme="nappe", plein=1, poses=10, tons=(4, 9), lisse=1,
                       titre="Changer le mur",
                       types=[("mur-rideau:Mur-rideau", "travées alternées", {"largeurs": "1500, 500", "hauteurs": "1400"}),
                              ("mur-rideau:Mur-rideau", "trame décalée", {"largeurs": "1200", "hauteurs": "900", "decalage_u": 0.5}),
                              ("mur-rideau:Mur-rideau", "facettes planes", {"largeurs": "1000", "hauteurs": "1050", "mode": 0, "forme": 0})],
                       points=[(2.7 * i, 0, 1.4 * j) for i in range(4) for j in range(4)], tire=6, de=(0.9, -3.0, 0.3), puis=(15, (0.2, 2.6, 0.2)), regard=(-26, 17)),
    "escalier": dict(outil="escalier:tremie", reglages={}, forme="fermee",
                     types=[("escalier:tremie", "Quart tournant balancé", {"type_tremie": "quart_balance"}), ("escalier:tremie", "Demi-tour balancé", {"type_tremie": "demi_jour"}),
                            ("escalier:tremie", "Hélicoïdal à noyau", {"type_tremie": "helice_noyau"})],
                     points=RECT(2.4, 2.4), regard=(-32, 30), **AGRANDI(1.3, 0.5)),
    "fenetre": dict(outil="fenetre", reglages={}, forme="mur", dessus=1, titre="Changer les ouvrants",
                    types=[("fenetre", "deux vantaux", {"decoupage": "grille", "vantaux": 2}),
                           ("fenetre", "trois vantaux", {"decoupage": "grille", "vantaux": 3}), ("fenetre", "rectangle", {"decoupage": "inscrit_court"})],
                    points=[(0.8, 0, 1.25), (1.5, 0, 0.6), (2.2, 0, 1.25), (1.5, 0, 1.9)], tire=3, de=(0, 0, 0.4), regard=(-24, 14)),
    "porte": dict(outil="porte:battante", reglages={"mouvement": "tire", "angle": 50.0, "ouvre2": True, "decor": "panneaux"}, forme="porte", dessus=1, titre="Changer la porte",
                  types=[("porte:battante", "deux vantaux", {"type": "double", "mouvement": "tire", "angle": 50.0, "ouvre2": True, "decor": "panneaux"}),
                         ("porte:battante", "coulissante", {"type": "applique", "course": 35.0, "decor": "panneaux"}), ("porte:battante", "passage libre", {"type": "passage"})],
                  points=[(1.95, 0, 0), (2.8, 0, 0), (2.8, 0, 2.05), (1.95, 0, 2.05)], tire=3, de={0: (-0.4, 0, 0), 2: (0, 0, 0.2), 3: (-0.4, 0, 0.2)}, regard=(-24, 14)),
    "moulure": dict(outil="moulure:corniche_doucine", reglages={}, forme="libre", traits="souder",
                    types=[("moulure:corniche_gradins", "Corniche à gradins"), ("moulure:plinthe_doucine", "Plinthe à doucine"), ("moulure:cimaise_joncs", "Cimaise à joncs")],
                    points=[(1.1, -0.05, 0), (0.75, 0.1, 0), (0.35, -0.12, 0), (0, 0, 0)], tire=2, de=(0, -0.22, 0), regard=(-22, 24)),
    "cuisine": dict(outil="cuisine:Complète", reglages={}, forme="polyligne", titre="Changer la cuisine",
                    types=[("cuisine:Sans hauts", "sans meubles hauts"), ("cuisine:Complète", "façades à cadre et tiroirs", {"facades": "cadre_large", "decoupe": "casseroliers", "prise": "barre"}),
                           ("cuisine:Îlot", "îlot", {})],
                    points=[(0, 0, 0), (3.0, 0, 0)], tire=1, de=(1.5, 0, 0), regard=(-28, 24), suit=2),
    "banquette": dict(outil="banquette:Japandi sur socle bois", reglages={}, forme="libre", tons=(5, 16),
                      types=[("banquette:Brasserie capitonnée", "Brasserie capitonnée"), ("banquette:Art déco cannelée", "Art déco cannelée"),
                             ("banquette:Dossier haut de restaurant", "Dossier haut")],
                      points=[(4.6, 0.2, 0), (3.0, 0, 0), (1.5, 0, 0), (0, 0.2, 0)], tire=1, de=(0, 0.7, 0), regard=(-18, 32)),
    "cadres": dict(outil="emprise:cadres", reglages={}, forme="fermee", plein=1, titre="Changer d'accrochage",
                   types=[("emprise:cadres", "grille", {"strategie": "grille"}), ("emprise:cadres", "rangées", {"strategie": "rangees"}), ("emprise:cadres", "serré", {"strategie": "tasse"})],
                   points=[(0, 0, 0.9), (2.0, 0, 0.9), (2.0, 0, 2.3), (0, 0, 2.3)], tire=2, de={1: (1.2, 0, 0), 2: (1.2, 0, 0.3), 3: (0, 0, 0.3)}, regard=(-20, 10)),
    "mobilier": dict(outil="emprise:tables", reglages={}, forme="fermee",
                     types=[("emprise:salons", "Salons", {"graine": 3}), ("emprise:contour", "Le long des murs"), ("emprise:vitrines", "Bibliothèques")],
                     points=RECT(5.6, 4.0), regard=(-28, 40), **AGRANDI(3.2, 2.2)),
    "luminaires": dict(outil=LE_LONG, reglages={}, forme="libre", titre="Changer de luminaire",
                       types=[(LE_LONG, "disque", {"element_a": "gdl:gen:Suspension disque"}),
                              (LE_LONG, "papier", {"element_a": "gdl:gen:Suspension en papier"}),
                              (LE_LONG, "verre opale", {"element_a": "gdl:gen:Suspension en verre opale"})],
                       points=[(0, 0, 0), (1.25, -0.4, 0), (2.7, 0.35, 0), (4.0, -0.25, 0)], tire=1, de=(0.1, -1.0, 0), regard=(-18, 24)),
    "tapis": dict(outil="tapis:losanges", reglages={}, forme="fermee", poses=10, titre="Changer de modèle",
                  types=[("tapis:kilim_bandes", "Kilim à bandes"), ("tapis:berbere_losanges", "Berbère à poils"), ("tapis:deco_eventails", "Art déco à éventails")],
                  points=RECT(2.0, 1.5), regard=(-28, 40), **AGRANDI(1.2, 0.6)),
    "coussins": dict(outil="coussin:Décor", reglages={}, forme="fermee", poses=10, lisse=1, titre="Changer de coussin",
                     types=[("coussin:À passepoil", "À passepoil"), ("coussin:À bouton", "À bouton"), ("coussin:Galette capitonnée", "Galette capitonnée")],
                     points=RECT(0.45, 0.45), regard=(-28, 30), **AGRANDI(0.25, 0.0)),
    "rideau": dict(outil="rideau", reglages={}, forme="surface", haut=2.5, plein=1, poses=10, titre="Changer le rideau",
                   types=[("rideau", "entrouvert", {"ouverture": 0.5}), ("rideau", "un seul vantail", {"vantaux": 1, "ouverture": 0.6}), ("rideau", "tuyaux d'orgue", {"tete": "tuyau"})],
                   points=[(0, 0, 0), (1.0, 0, 0), (2.0, 0, 0), (3.0, 0, 0)], tire=1, de=(0.1, -0.9, 0), regard=(-20, 18)),
    "pieds": dict(outil="pieds:fuseau", reglages={"pied_hauteur": 0.72}, forme="fermee",
                  types=[("pieds:sabre", "Sabre"), ("pieds:croix", "Croix"), ("pieds:tulipe", "Tulipe")],
                  points=RECT(1.3, 0.8), regard=(-28, 24), **AGRANDI(1.1, 0.1)),
    "vegetation": dict(outil="emprise:vegetation", reglages=SEMIS("Arbre de rue jeune (tilleul tige)", "Olivier", "Laurier-tin"), forme="anneau", traits=False, tons=(4, 20), titre="Changer d'espèce",
                       types=[("emprise:vegetation", "Bouleau", SEMIS("Bouleau verruqueux", "Amélanchier en cépée", "Hortensia")),
                              ("emprise:vegetation", "Palmier", SEMIS("Palmier des Canaries", "Laurier-tin", "Miscanthus (roseau de Chine)")),
                              ("emprise:vegetation", "Cyprès", SEMIS("Cyprès de Provence", "Olivier", "Buis taillé en boule"))],
                       points=[(0, 6.5, 0), (4, 0.6, 0), (10, 6.5, 0), (16, 0.6, 0), (20, 6.5, 0), (15, 12.5, 0), (5, 12.5, 0)], tire=2, de=(0, -6.2, 0), regard=(-14, 34), poses=10, suit=2),
    "tour": dict(outil="profil:poire", reglages=TRAPU, forme="point", dessus=1, seul=1, lisse=1, tons=(4, 9), titre="Changer de modèle",
                 types=[("profil:torsade", "Torsade"), ("profil:colonnette", "Colonnette cannelée"), ("profil:fuseaux", "Fuseaux et bagues")],
                 tire=0, de=(0.036, 0), regard=(-14, 12)),
    "ceramiques": dict(outil="ceramique:vase_epaule", reglages={}, forme="point", dessus=1, seul=1, lisse=1, tons=(4, 9), titre="Changer de modèle",
                       types=[("ceramique:pichet", "Pichet"), ("ceramique:cruche", "Cruche à deux anses"), ("ceramique:verre_pied", "Verre à pied")],
                       tire=1, de=(0.042, -0.04), regard=(-14, 14)),
}

# Par thème : encre des arêtes, face à l'ombre, face éclairée. Contrôlé sur les fonds de carte de plugin/PaletteDemo.cs.
THEMES = (((70, 74, 80), (176, 180, 186), (250, 250, 251)), ((206, 209, 214), (92, 95, 101), (150, 153, 159)))


# ----------------------------------------------------------------------------
# Géométrie : l'outil posé sur chaque étape
# ----------------------------------------------------------------------------
def doux(t):
    return t * t * (3 - 2 * t)


def profils(d, n):
    """[(réglages, demi-profil, points tirables)], puis les réglages de chaque type de la fin, d'un outil posé en un point, pendant qu'on tire un point de son profil. Calcul et gestes de l'outil :
    tour_edit et terre_edit. En mètres, le profil dans le plan qui fait face au regard."""
    sys.path.insert(0, os.path.join(RACINE, "rhino"))
    import terre_edit
    import terre_plan
    import tour_edit
    import tour_plan
    tour = d["outil"].startswith("profil:")
    G = tour_edit if tour else terre_edit

    def depart(outil):
        v = G.accorder({"modele": outil.split(":")[1], "usage": tour_edit.TOURNEE}, "modele")
        for k, x in d["reglages"].items():
            v = G.accorder(dict(v, **{k: x}), k)
        return v
    v = depart(d["outil"])
    cle = "pile" if tour else "profil"
    prises = lambda p: [q for q in G.poignees(p) if q[0] != "h"]                # « h » est sur l'axe, pas sur le profil
    nom, r, z = prises(v[cle])[d["tire"]]
    a, out = math.radians(d["regard"][0]), []
    ici = lambda r, z: [r * math.cos(a), r * math.sin(a), z]
    for i in range(n):
        t = i / (n - 1.0)
        w = G.accorder(dict(v, **{cle: G.tirer(v[cle], nom, r + d["de"][0] * t, z + d["de"][1] * t)}), cle)
        c = tour_plan.piece(w["pile"]["es"]).contour if tour else terre_plan.dehors(w)
        out.append(({cle: w[cle]}, [ici(*p) for p in c], [ici(*q[1:]) for q in prises(w[cle])]))
    # la pile entière, et non hauteur et section : donnés ensemble à curiosity.poser, la seconde se perd
    return out, [{cle: depart(o)[cle]} if d["reglages"] else {} for o, _nom in d["types"]]


def etapes(d):
    """Les poses à faire. « de » : déplacement du point tiré, ou {rang du point: déplacement} quand d'autres suivent."""
    out, plus = [], dict(forme=d.get("forme", "spline"), haut=d.get("haut", 0), suit=d.get("points") if d.get("suit") else None)
    de = d["de"] if isinstance(d["de"], dict) else {d["tire"]: d["de"]}
    n = min(ETAPES, d.get("poses", ETAPES))
    if d.get("forme") == "point":
        E, fins = profils(d, n)
        out = [dict(plus, outil=d["outil"], reglages=r, trace=c, points=P) for r, c, P in E]
        d = dict(d, types=[(o, nom, r) for (o, nom), r in zip(d["types"], fins)])
        plus["trace"] = out[-1]["trace"]
    for i in range(0 if out else n):
        t = i / (n - 1.0)
        P = [list(p) for p in d["points"]]
        for k, v in de.items():
            P[k] = [a + b * t for a, b in zip(P[k], v)]
        out.append(dict(plus, outil=d["outil"], reglages=d["reglages"], points=P))
    for i in range(1, n if "puis" in d else 0):      # second geste : un autre point, tiré à son tour
        k, v = d["puis"]
        P = [list(p) for p in out[n - 1]["points"]]
        P[k] = [a + b * i / (n - 1.0) for a, b in zip(P[k], v)]
        out.append(dict(out[0], points=P))
    return out + [dict(plus, suit=d.get("points") if d.get("suit") == 2 else None, outil=o, reglages=(r or [d["reglages"]])[0], points=out[-1]["points"], type=nom) for o, nom, *r in d["types"]]


def geometrie(cles, tmp):
    """{clé: [étape]} ; une étape : {"courbe", "points", "pieces": [(maillage, matrice)]}. Les poses sont réparties sur FILS processus."""
    import concurrent.futures
    sys.path.insert(0, ICI)
    import hors_rhino
    import test_courbes_ouvertes as T
    if hors_rhino.manque():
        sys.exit("Introuvable sur ce poste : " + hors_rhino.manque())
    code = T.copier(tmp)
    hors_rhino.construire()

    def lot(arg):
        cle, k = arg
        d, base = DEMOS[cle], os.path.join(tmp, "%s-%d" % (cle, k))
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump({"etapes": etapes(d)[k::FILS]}, f)
        r = hors_rhino.lancer(os.path.join(code, "tools", "hors_rhino", "demos.py"), code, base + ".json", base + "-r.json",
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if not os.path.exists(base + "-r.json"):
            raise RuntimeError(r.stdout.decode("utf-8", "replace")[-3000:])
        with open(base + "-r.json", encoding="utf-8") as f:
            g = json.load(f)
        for m in sorted(set(m for e in g["etapes"] for m in e["messages"])):
            print("  %s : %s" % (cle, m))
        return cle, k, [{"courbe": e["courbe"], "isos": e.get("isos"), "pieces": [(g["blocs"][c], x) for c, x in e["pieces"]]} for e in g["etapes"] + ([{"courbe": [], "pieces": g["decor"]}] if g["decor"] and k == 0 else [])]
    out, decor = {c: [None] * len(etapes(DEMOS[c])) for c in cles}, {}
    with concurrent.futures.ThreadPoolExecutor(FILS) as ex:
        for cle, k, es in ex.map(lot, [(c, k) for c in cles for k in range(min(FILS, len(out[c])))]):
            n = len(out[cle][k::FILS])
            out[cle][k::FILS] = es[:n]
            decor.update((cle, d) for d in es[n:])
    for c in cles:
        for e, P in zip(out[c], etapes(DEMOS[c])):
            e.update(P)
        if c in decor:
            out[c].append(dict(decor[c], decor=1))
    return out


# ----------------------------------------------------------------------------
# Dessin (dans un Python qui a numpy)
# ----------------------------------------------------------------------------
class Vue(object):
    """Axonométrie : mètres -> points de l'image (x à droite, y vers le bas) et profondeur (grande : loin)."""
    def __init__(self, regard, tout):
        import numpy as np
        a, h = [math.radians(v) for v in regard]
        self.x = np.array([math.cos(a), math.sin(a), 0.0])
        self.fond = np.array([-math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), -math.sin(h)])
        self.haut = np.cross(self.x, self.fond)
        q = self.brut(tout)
        lo, hi = q.min(0), q.max(0)
        self.k = min((L - 36) / (hi[0] - lo[0]), (H - 36) / (hi[1] - lo[1]))
        self.o = np.array([L / 2.0, H / 2.0]) - self.k * (lo + hi)[:2] / 2

    def brut(self, S):
        import numpy as np
        S = np.asarray(S, float)
        return np.stack([S @ self.x, -(S @ self.haut), S @ self.fond], 1)

    def __call__(self, S):
        q = self.brut(S)
        q[:, :2] = q[:, :2] * self.k + self.o
        return q


def aretes(S, F, N, souder=False):
    """Arêtes à dessiner d'un maillage : vives (plus de 30°, davantage pour deux faces tournées vers le regard : un tube
    reste lisse), de bord, ou de contour (une face vue, l'autre non). N : normales, et leur part vers le regard en quatrième."""
    voisins, num, ids = {}, {}, []
    for p in S:
        ids.append(num.setdefault(tuple(round(float(v), 4) for v in p), len(num)))
    for i, f in enumerate(F):
        for a, b in zip(f, f[1:] + f[:1]):
            if ids[a] != ids[b]:
                voisins.setdefault((min(ids[a], ids[b]), max(ids[a], ids[b])), []).append((i, a, b, ids[a] < ids[b]))
    out = []
    for v in voisins.values():
        def lisse(p, q):                                     # q à l'envers de p : sa normale est retournée
            a, b = N[p[0]], N[q[0]] * (-1 if p[3] == q[3] else 1)
            return float(a @ b) >= math.cos(math.radians(30)) and (a[3] < 0) == (b[3] < 0)
        if len(v) != 2 and not souder or not any(lisse(p, q) for i, p in enumerate(v) for q in v[:i]):     # souder : à un joint, deux faces se prolongent
            out.append(v[0][1:3])
    return out


def coude(a, b, c):
    """Vrai si le contour tourne en b."""
    import numpy as np
    u, v = np.subtract(b, a), np.subtract(c, b)
    return np.linalg.norm(np.cross(u, v)) > 1e-3 * np.linalg.norm(u) * np.linalg.norm(v)


def eventail(b):
    """Un contour convexe en triangles ou quadrilatère, sans triangle plat (des points alignés sur un côté) ; None s'il ne s'y prête pas."""
    import numpy as np
    n = len(b)
    if n in (3, 4):
        return [list(range(n))]
    essais = []
    for k in range(n if n < 9 else 0):
        T = [[k, (k + i) % n, (k + i + 1) % n] for i in range(1, n - 1)]
        A = [np.cross(np.subtract(b[j], b[i]), np.subtract(b[l], b[i])) for i, j, l in T]
        N = sum(A) / max(1e-12, np.linalg.norm(sum(A)))
        aires = [float(a @ N) for a in A]
        essais.append((min(map(abs, aires)) if min(aires) > -0.02 * max(aires) else 0, T))      # à peine rentrant : accepté
    return max(essais, key=lambda e: e[0])[1] if essais and max(e[0] for e in essais) > 1e-12 else None


def adoucir(F, N, clartes):
    """Clarté de chaque coin de chaque face : moyenne des faces voisines presque dans le même plan. Une surface courbe n'a plus de facettes."""
    autour = {}
    for i, f in enumerate(F):
        for s in f:
            autour.setdefault(s, []).append(i)
    return [[sum(clartes[j] for j in V) / len(V) for V in ([j for j in autour[s] if float(N[i][:3] @ N[j][:3]) > 0.94] or [i] for s in f)] for i, f in enumerate(F)]


def dessiner(e, vue, traits=True, lisse=False):
    """traits : arêtes dessinées (un feuillage s'en passe). Une étape -> (couverture, encre, clarté), trois plans de L x H points à NET pixels par point, de 0 à 1."""
    import numpy as np
    n = NET * FIN
    w, h = L * n, H * n
    prof, clair, encre = np.full((h, w), 1e9), np.zeros((h, w)), np.zeros((h, w), bool)
    lum = np.array([-0.35, -0.55, 0.76])

    def tri(p, c, trait, laine=None):
        q = p[:, :2]
        x0, y0 = np.maximum(np.floor(q.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, (w, h))
        if x1 <= x0 or y1 <= y0:
            return
        (ax, ay), (bx, by), (cx, cy) = q
        det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(det) < 1e-9:
            return
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        u = ((X - ax) * (cy - ay) - (cx - ax) * (Y - ay)) / det
        v = ((bx - ax) * (Y - ay) - (X - ax) * (by - ay)) / det
        z = p[0, 2] + u * (p[1, 2] - p[0, 2]) + v * (p[2, 2] - p[0, 2])
        vu = (u >= 0) & (v >= 0) & (u + v <= 1) & (z < prof[y0:y1, x0:x1])
        prof[y0:y1, x0:x1][vu] = z[vu]
        if laine:                                            # tapis : la laine que l'outil a nouée à cet endroit
            (a, b, c2), (nx, ny, tons, cases) = laine
            s, t = a[0] + u * (b[0] - a[0]) + v * (c2[0] - a[0]), a[1] + u * (b[1] - a[1]) + v * (c2[1] - a[1])
            c = filer(c, tons[cases[np.clip(((1 - t) * ny).astype(int), 0, ny - 1), np.clip((s * nx).astype(int), 0, nx - 1)]])[vu]
        clair[y0:y1, x0:x1][vu] = (c[0] + u * (c[1] - c[0]) + v * (c[2] - c[0]))[vu] if isinstance(c, list) else c
        encre[y0:y1, x0:x1][vu] = trait
    filer = lambda c, ton: c - 0.75 * (0.9 - ton)            # une laine sombre : plus sombre que toute face à l'ombre
    lignes, pieces = [], e["pieces"]
    if traits == "souder":                               # un volume rendu en morceaux : pas de trait à leurs joints
        S, F, reste = [], [], []
        for m, x in pieces:
            P = [[q for i, q in enumerate(b) if math.dist(q, b[i - 1]) > 1e-6] for b in [c[0] for c in m.get("P", ()) if len(c) == 1]]
            P = [[q for i, q in enumerate(b) if len(b) < 4 or coude(b[i - 1], q, b[(i + 1) % len(b)])] for b in P]
            T = [eventail(b) for b in P]                     # une face plane simple rejoint le maillage commun
            reste.append(({"S": [], "F": [], "P": [c for c in m.get("P", ()) if len(c) > 1] + [[b] for b, f in zip(P, T) if f is None]}, x))
            m = {"S": list(m["S"]), "F": list(m["F"])}
            for b, f in zip(P, T):
                if f is not None:
                    m["F"] += [[i + len(m["S"]) for i in g] for g in f]
                    m["S"] += b
            x = np.array(x).reshape(3, 4)
            F += [[i + len(S) for i in f] for f in m["F"]]
            S += (np.array(m["S"]).reshape(-1, 3) @ x[:, :3].T + x[:, 3]).tolist()
        pieces = [({"S": S, "F": F}, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])] + reste

    def pan(B):
        """Face plane découpée : remplie d'un coup, trous compris (règle pair-impair)."""
        b, Q = B[0], [vue(b) for b in B]
        a = np.cross(b, np.roll(b, -1, 0)).sum(0)
        a = a / max(1e-12, np.linalg.norm(a))
        if abs(a @ vue.fond) < 1e-3:
            return
        for q in Q:
            q[:, :2] *= n
        q = np.concatenate(Q)
        x0, y0 = np.maximum(np.floor(q.min(0)[:2]).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(0)[:2]).astype(int) + 1, (w, h))
        if x1 <= x0 or y1 <= y0:
            return
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        dedans = np.zeros(X.shape, bool)
        for q1 in Q:
            for (ax, ay, _u), (bx, by, _v) in zip(q1, np.roll(q1, -1, 0)):
                if ay != by:
                    dedans ^= ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
        c = np.linalg.lstsq(np.column_stack([q[:, :2], np.ones(len(q))]), q[:, 2], rcond=None)[0]
        z = c[0] * X + c[1] * Y + c[2]
        vu = dedans & (z < prof[y0:y1, x0:x1])
        s = a if a @ vue.fond < 0 else -a
        prof[y0:y1, x0:x1][vu] = z[vu]
        clair[y0:y1, x0:x1][vu] = 0.5 + 0.5 * float(s @ lum) / float(np.linalg.norm(lum))
        encre[y0:y1, x0:x1][vu] = False
        if traits:
            lignes.extend(l for q1 in Q for l in zip(q1, np.roll(q1, -1, 0)))
    for m, x in pieces:
        x = np.array(x).reshape(3, 4)
        S = np.array(m["S"]).reshape(-1, 3) @ x[:, :3].T + x[:, 3]
        P = vue(S)
        P[:, :2] *= n
        N = []
        for f in m["F"]:
            a = np.cross(S[f[1]] - S[f[0]], S[f[2]] - S[f[0]]) + (np.cross(S[f[2]] - S[f[0]], S[f[3]] - S[f[0]]) if len(f) > 3 else 0)
            a = a / max(1e-12, np.linalg.norm(a))
            N.append(np.append(a, a @ vue.fond))
        T = m.get("T")
        if T:
            T = (T[0], T[1], np.array(T[2]), np.array([int(q, 16) for q in T[3]]).reshape(T[1], T[0]))
        clartes = [0.5 + 0.5 * float((a[:3] if a[3] < 0 else -a[:3]) @ lum) / float(np.linalg.norm(lum)) for a in N]      # vue de dos : même lumière que de face
        coins = adoucir(m["F"], N, clartes) if lisse else None
        for k, (f, a) in enumerate(zip(m["F"], N)):
            c = clartes[k]
            c = filer(c, m["C"]) if "C" in m else c
            for q in [[0, 1, 2]] + ([[0, 2, 3]] if len(f) > 3 else []):
                t = [f[i] for i in q]
                tri(P[t], [coins[k][i] for i in q] if lisse else c, False, ([m["U"][i] for i in t], T) if T else None)
        if traits and "C" not in m:                      # ni sur des franges ni sur des brins : ils deviendraient noirs
            lignes += [(P[a], P[b]) for a, b in aretes(S, [list(f) for f in m["F"]], N, traits == "souder")]
        for boucles in m.get("P", ()):
            pan([np.array(b) @ x[:, :3].T + x[:, 3] for b in boucles])
    for a, b in lignes:                                  # un trait : un rectangle fin, à peine devant ses faces
        d = b[:2] - a[:2]
        lg = np.linalg.norm(d)
        if lg < 1e-6:
            continue
        t = np.array([-d[1], d[0]]) / lg * 0.25 * n
        q = np.array([np.append(a[:2] + t, a[2]), np.append(b[:2] + t, b[2]), np.append(b[:2] - t, b[2]), np.append(a[:2] - t, a[2])])
        q[:, 2] -= 0.012
        tri(q[[0, 1, 2]], 0, True)
        tri(q[[0, 2, 3]], 0, True)
    moy = lambda A: A.reshape(H * NET, FIN, L * NET, FIN).mean((1, 3))
    couv = moy((prof < 1e8).astype(float))
    face = moy(np.where((prof < 1e8) & ~encre, clair, 0.0))
    if not traits:                                       # feuillage : une part d'encre partout, sinon il se perd dans le fond
        return couv, 0.4 * couv, 0.6 * face
    return couv, moy(encre.astype(float)), face


def png(chemin, idx, palette):
    """Image à palette : idx (hauteur, largeur) d'octets, palette [(r, v, b, a)]."""
    import numpy as np
    morceau = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    h, w = idx.shape
    brut = np.concatenate([np.zeros((h, 1), np.uint8), idx.astype(np.uint8)], 1).tobytes()
    comp = zlib.compressobj(9, zlib.DEFLATED, 15, 9)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
                + morceau(b"PLTE", bytes(v for c in palette for v in c[:3])) + morceau(b"tRNS", bytes(c[3] for c in palette))
                + morceau(b"IDAT", comp.compress(brut) + comp.flush()) + morceau(b"IEND", b""))


def planche(cle, es, sortie):
    import numpy as np
    d = DEMOS[cle]
    n = sum("type" not in e and "decor" not in e for e in es)
    cases = list(range(len(es)))                    # case de la planche pour chaque étape ; plusieurs étapes peuvent partager la leur
    courbes = es
    if "paliers" in d:
        poses = sorted(set(int(round(k * (n - 1.0) / d["paliers"])) for k in range(d["paliers"] + 1)))
        cases = [sum(p <= i for p in poses) - 1 if i < n else len(poses) + i - n for i in range(len(es))]
        es = [es[p] for p in poses] + es[n:]
    tout = [p for e in courbes for p in e["courbe"] + (e["points"] if e.get("isos") else [])]
    for e in es:
        for m, x in e["pieces"]:
            x = np.array(x).reshape(3, 4)
            tout.extend((np.array(m["S"] + [s for q in m.get("P", ()) for b in q for s in b]).reshape(-1, 3) @ x[:, :3].T + x[:, 3]).tolist())
    vue = Vue(d["regard"], tout)
    with multiprocessing.Pool(FILS) as p:
        plans = p.starmap(dessiner, [(e, vue, d.get("traits", True), d.get("lisse", False)) for e in es])
    vus = np.argwhere(sum(p[0] for p in plans) > 0)
    (y0, x0), (y1, x1) = vus.min(0) // NET, vus.max(0) // NET + 1        # au point près : la carte pose l'image sans la décaler
    y0, x0, y1, x1 = max(0, y0 - 1), max(0, x0 - 1), min(H, y1 + 1), min(L, x1 + 1)     # un point de marge : rien de la case voisine
    for theme, (encre, ombre, jour) in zip(("clair", "sombre"), THEMES):
        images = []
        for couv, trait, face in plans:
            c = np.maximum(couv, 1e-9)[..., None]
            f = np.maximum(couv - trait, 1e-9)[..., None]
            s = np.clip((face[..., None] / f - 0.45) / 0.5, -1.2 if cle == "tapis" else 0, 1)
            rgb = (np.array(encre) * trait[..., None] + (np.array(ombre) * (1 - s) + np.array(jour) * s) * (couv - trait)[..., None]) / c
            fin, pas = d.get("tons", (7, 12))
            a = np.round(couv * fin) / fin * 255                         # huit transparences, seize clartés
            v = np.round(rgb.mean(-1) / pas) * pas
            teinte = np.array(encre) - np.mean(encre)
            p = np.concatenate([np.clip(v[..., None] + teinte, 0, 255), a[..., None]], 2).round().astype(int)
            p[a == 0] = 0
            images.append(p[y0 * NET:y1 * NET, x0 * NET:x1 * NET])
        h, w = images[0].shape[:2]
        lignes = int(math.ceil(len(images) / float(COLONNES)))
        tout = np.zeros((lignes * h, COLONNES * w, 4), int)
        for i, im in enumerate(images):
            y, x = divmod(i, COLONNES)
            tout[y * h:(y + 1) * h, x * w:(x + 1) * w] = im
        code = (tout * np.array([1 << 24, 1 << 16, 1 << 8, 1])).sum(-1)
        pal, idx = np.unique(code, return_inverse=True)
        if len(pal) > 256:
            raise RuntimeError("%s : %d couleurs, 256 au plus" % (cle, len(pal)))
        png(os.path.join(sortie, "%s-%s.png" % (cle, theme)), idx.reshape(code.shape), [((c >> 24) & 255, (c >> 16) & 255, (c >> 8) & 255, c & 255) for c in pal.tolist()])
    nb = lambda S: " ".join("%.1f %.1f" % (x, y) for x, y in vue(S)[:, :2])
    with open(os.path.join(sortie, cle + ".txt"), "w", encoding="utf-8") as f:
        f.write("# Fait par tools/demos_palette.py, lu par plugin/PaletteDemo.cs. Coordonnées en points, dans une image de %d x %d.\n" % (L, H))
        f.write("image %d %d %d %d %d\ntire %d\n" % (x0, y0, x1 - x0, y1 - y0, COLONNES, d["tire"]))
        for k in ("titre", "plein", "dessus", "seul"):
            if k in d:
                f.write("%s %s\n" % (k, d[k]))
        if "puis" in d:
            f.write("puis %d %d\n" % (d["puis"][0], min(ETAPES, d.get("poses", ETAPES)) - 1))
        if courbes[0].get("isos"):
            f.write("grille %d %d\n" % (4, 4))
        if len(es) < len(courbes):
            f.write("cases %s\n" % " ".join(map(str, cases)))
        pas = 4 if d.get("forme", "spline") == "spline" else 1
        for e in courbes:
            f.write("decor %d\n" % (len(es) - 1) if "decor" in e else "type %s\n" % e["type"] if "type" in e else
                    "courbe %s\npoints %s\n" % (nb(e["courbe"][::pas]), nb(e["points"])))
            if e.get("isos") and e is courbes[0]:       # cachées ensuite par l'objet
                f.write("isos %d %s\n" % (len(e["isos"][0][::3]), nb([p for l in e["isos"] for p in l[::3]])))
    print("%s : %d étapes, %d Ko" % (cle, len(courbes), sum(os.path.getsize(os.path.join(sortie, cle + x)) for x in ("-clair.png", "-sombre.png", ".txt")) // 1024))


def python_numpy():
    for p in [os.environ.get("CURIOSITY_NUMPY")] + glob.glob("/Applications/Blender.app/Contents/Resources/*/python/bin/python3.*") + [sys.executable]:
        if p and subprocess.call([p, "-c", "import numpy"], stderr=subprocess.DEVNULL) == 0:
            return p
    sys.exit("Aucun Python avec numpy : installer Blender, ou donner CURIOSITY_NUMPY.")


def main():
    args = sys.argv[1:]
    option = lambda n: args.pop(args.index(n) + 1) if n in args else None
    sortie, garde = option("--sortie") or SORTIE, option("--garder")
    if "--rapide" in args:
        global ETAPES
        ETAPES = 2
    dessin = option("--dessiner")
    inconnus = [a for a in args if a not in DEMOS and a not in ("--rapide", "--sortie", "--garder", "--dessiner")]
    if inconnus:                                    # sinon une faute de frappe referait tout, dans le dépôt
        sys.exit("Inconnu : %s.\n%s" % (", ".join(inconnus), __doc__))
    cles = [a for a in args if not a.startswith("--")] or sorted(DEMOS)
    if dessin:
        with open(dessin, encoding="utf-8") as f:
            return planche(cles[0], json.load(f), sortie)
    os.makedirs(sortie, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ou = garde or tmp
        os.makedirs(ou, exist_ok=True)
        fichier = lambda c: os.path.join(ou, c + "-geometrie.json")
        manque = [c for c in cles if not os.path.exists(fichier(c))]
        if manque:
            for c, es in geometrie(manque, tmp).items():
                with open(fichier(c), "w", encoding="utf-8") as f:
                    json.dump(es, f)
        py = python_numpy()
        for c in cles:
            subprocess.check_call([py, "-B", os.path.abspath(__file__), c, "--sortie", sortie, "--dessiner", fichier(c)])


if __name__ == "__main__":
    main()
